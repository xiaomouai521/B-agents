"""业务服务层：把课程、SRS、游戏化、家长报告串成闭环。

分层意图：
- api.py 只做鉴权与参数校验；
- services.py 承载全部教学决策（这是产品真正的护城河，而不是 UI）；
- 每个决策都能被单测覆盖，也能被换到 PostgreSQL 而不改调用方。
"""
from __future__ import annotations

import json
import re
import secrets
import sqlite3
import uuid
from datetime import date, datetime, timedelta, timezone

from fastapi import HTTPException

from . import billing
from . import gamification as g
from . import story_library
from . import tutor
from .config import settings
from .curriculum import (
    Item,
    build_options,
    build_review_steps,
    example_sentence,
    get_curriculum,
    lesson_plan,
    pick_items,
    review_plan,
)
from .db import q, q1, tx
from .security import pin_hash, verify_pin
from .srs import Card, grade_from_answer, priority, review

cur = get_curriculum()

MASTERY_REPS = 2
MASTERY_GRADES = (2, 3)


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def today() -> date:
    return datetime.now(timezone.utc).date()


# ------------------------------------------------------------------ 家庭 / 孩子
def create_family(pin: str) -> dict:
    with tx() as conn:
        code = "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(6))
        fid = uuid.uuid4().hex
        conn.execute(
            "INSERT INTO families(id, code, pin_hash, created_at) VALUES (?,?,?,?)",
            (fid, code, pin_hash(pin), now()),
        )
    return {"family_id": fid, "family_code": code}


def login_family(code: str, pin: str) -> dict:
    with tx() as conn:
        fam = q1(conn, "SELECT * FROM families WHERE code = ?", (code.upper().strip(),))
        if not fam or not verify_pin(pin, fam["pin_hash"]):
            raise HTTPException(status_code=401, detail="家庭码或 PIN 不正确")
        kids = q(conn, "SELECT * FROM children WHERE family_id = ? ORDER BY created_at", (fam["id"],))
    return {"family_id": fam["id"], "code": fam["code"], "plan": fam["plan"], "children": kids}


def create_child(
    family_id: str,
    name: str,
    age: int,
    daily_goal: int = 10,
    avatar: str = "sprout",
    consent: bool = False,
) -> dict:
    if not 3 <= age <= 12:
        raise HTTPException(status_code=400, detail="目前支持 3-12 岁")
    try:
        billing.enforce(family_id, "children")
    except billing.QuotaExceeded as exc:
        raise HTTPException(status_code=402, detail=exc.payload)
    if not consent:
        # COPPA / GDPR-K 的最低要求：没有监护人同意，不建儿童档案
        raise HTTPException(status_code=400, detail="需要监护人同意后才能创建孩子档案")
    level = cur.level_for_age(age)
    cid = uuid.uuid4().hex
    with tx() as conn:
        conn.execute(
            "INSERT INTO children(id, family_id, name, age, level_id, daily_goal, avatar, consent_at, created_at)"
            " VALUES (?,?,?,?,?,?,?,?,?)",
            (cid, family_id, name.strip()[:24], age, level.id, max(5, min(30, daily_goal)),
             avatar, now(), now()),
        )
        conn.execute(
            "INSERT INTO child_state(child_id, updated_at) VALUES (?,?)", (cid, now())
        )
    return get_child(cid)


def get_child(child_id: str) -> dict:
    with tx() as conn:
        child = q1(conn, "SELECT * FROM children WHERE id = ?", (child_id,))
    if not child:
        raise HTTPException(status_code=404, detail="找不到孩子档案")
    return child


def update_child_age(child_id: str, age: int) -> dict:
    """孩子长大一年后要能升到下一级——否则 A1 内容会跟着他到 12 岁。

    只改年龄与级别，保留 XP、连续天数与已掌握记录：升级不是重来。
    """
    if not 3 <= age <= 12:
        raise HTTPException(status_code=400, detail="目前支持 3-12 岁")
    level = cur.level_for_age(age)
    with tx() as conn:
        conn.execute(
            "UPDATE children SET age=?, level_id=? WHERE id=?", (age, level.id, child_id)
        )
    return get_child(child_id)


def list_children(family_id: str) -> list[dict]:
    with tx() as conn:
        return q(conn, "SELECT * FROM children WHERE family_id = ? ORDER BY created_at", (family_id,))


def set_daily_goal(child_id: str, minutes: int) -> dict:
    minutes = max(5, min(settings.max_daily_minutes, minutes))
    with tx() as conn:
        conn.execute("UPDATE children SET daily_goal = ? WHERE id = ?", (minutes, child_id))
    return get_child(child_id)


# ------------------------------------------------------------------ 状态聚合
def _state_row(conn: sqlite3.Connection, child_id: str) -> dict:
    row = q1(conn, "SELECT * FROM child_state WHERE child_id = ?", (child_id,))
    if not row:
        conn.execute("INSERT INTO child_state(child_id, updated_at) VALUES (?,?)", (child_id, now()))
        row = q1(conn, "SELECT * FROM child_state WHERE child_id = ?", (child_id,))
    return row  # type: ignore[return-value]


def _today_metrics(conn: sqlite3.Connection, child_id: str) -> dict:
    day = today().isoformat()
    events = q(
        conn,
        "SELECT * FROM practice_events WHERE child_id = ? AND substr(created_at,1,10) = ?",
        (child_id, day),
    )
    speaking = sum(1 for e in events if e["skill"] == "speaking")
    reviews = sum(1 for e in events if e.get("is_review"))
    new_items = sum(1 for e in events if not e.get("is_review"))
    answered = len(events)
    correct = sum(1 for e in events if e["correct"])
    done = q1(
        conn,
        "SELECT COALESCE(SUM(minutes),0) AS m FROM sessions WHERE child_id=?"
        " AND substr(completed_at,1,10) = ?",
        (child_id, day),
    )
    active = q1(
        conn,
        "SELECT COALESCE(SUM(answered),0) AS n FROM sessions WHERE child_id=? AND status='active'"
        " AND substr(started_at,1,10) = ?",
        (child_id, day),
    )
    minutes = round((done["m"] if done else 0) + (active["n"] if active else 0) * 0.5, 1)
    started = q1(
        conn,
        "SELECT COUNT(DISTINCT session_id) AS n FROM practice_events WHERE child_id=? AND substr(created_at,1,10)=?",
        (child_id, day),
    )
    questions = q1(
        conn,
        "SELECT COUNT(*) AS n FROM chat_messages WHERE child_id=? AND role='child' AND substr(created_at,1,10)=?",
        (child_id, day),
    )
    politeness = q1(
        conn,
        "SELECT COUNT(*) AS n FROM chat_messages WHERE child_id=? AND role='child'"
        " AND lower(content) LIKE '%please%' AND substr(created_at,1,10)=?",
        (child_id, day),
    )
    return {
        "answered": answered,
        "correct": correct,
        "accuracy": round(correct / answered, 3) if answered else 0.0,
        "speaking": speaking,
        "reviews": reviews,
        "new_items": new_items,
        "sessions": started["n"] if started else 0,
        "questions": questions["n"] if questions else 0,
        "politeness": politeness["n"] if politeness else 0,
        "minutes": minutes,
    }


def _week_metrics(conn: sqlite3.Connection, child_id: str) -> dict:
    start = (today() - timedelta(days=today().weekday())).isoformat()
    events = q(
        conn,
        "SELECT * FROM practice_events WHERE child_id=? AND substr(created_at,1,10) >= ?",
        (child_id, start),
    )
    days = {e["created_at"][:10] for e in events}
    stories = q1(
        conn,
        "SELECT COUNT(*) AS n FROM stories WHERE child_id=? AND substr(created_at,1,10) >= ?",
        (child_id, start),
    )
    minutes = q1(
        conn,
        "SELECT COALESCE(SUM(minutes),0) AS m FROM sessions WHERE child_id=?"
        " AND status='completed' AND substr(completed_at,1,10) >= ?",
        (child_id, start),
    )
    return {
        "days": len(days),
        "minutes": round(minutes["m"] if minutes else 0, 1),
        "answered": len(events),
        "speaking": sum(1 for e in events if e["skill"] == "speaking"),
        "stories": stories["n"] if stories else 0,
        "accuracy": round(sum(1 for e in events if e["correct"]) / len(events), 3) if events else 0.0,
    }


def _mastery(conn: sqlite3.Connection, child_id: str, level_id: str) -> dict:
    level = cur.level(level_id)
    rows = q(conn, "SELECT * FROM item_state WHERE child_id = ?", (child_id,))
    by_item = {r["item_id"]: r for r in rows}
    total = len(level.all_items())
    mastered = 0
    skill_counts = {s: {"mastered": 0, "total": 0} for s in ("listening", "speaking", "vocabulary", "phonics", "reading", "grammar")}
    unit_progress: dict[str, int] = {}
    for item in level.all_items():
        st = by_item.get(item.id)
        ok = bool(st and st["reps"] >= MASTERY_REPS and st["last_grade"] in MASTERY_GRADES)
        mastered += ok
        if ok:
            unit_progress[item.unit_id] = unit_progress.get(item.unit_id, 0) + 1
        for skill in item.skills:
            skill_counts.setdefault(skill, {"mastered": 0, "total": 0})
            skill_counts[skill]["total"] += 1
            if ok:
                skill_counts[skill]["mastered"] += 1
    return {
        "mastered": mastered,
        "total": total,
        "percent": round(mastered / total, 3) if total else 0.0,
        "skills": {
            k: {"mastered": v["mastered"], "total": v["total"],
                "percent": round(v["mastered"] / v["total"], 3) if v["total"] else 0.0}
            for k, v in skill_counts.items() if v["total"]
        },
        "units": unit_progress,
    }


def me_state(child_id: str) -> dict:
    with tx() as conn:
        child = q1(conn, "SELECT * FROM children WHERE id=?", (child_id,))
        if not child:
            raise HTTPException(status_code=404, detail="找不到孩子档案")
        st = _state_row(conn, child_id)
        tm = _today_metrics(conn, child_id)
        mastery = _mastery(conn, child_id, child["level_id"])
        badges = {b["badge_id"] for b in q(conn, "SELECT badge_id FROM badges WHERE child_id=?", (child_id,))}
        intention = q1(conn, "SELECT * FROM intentions WHERE child_id=?", (child_id,))
        due_count = q1(
            conn,
            "SELECT COUNT(*) AS n FROM item_state WHERE child_id=? AND reps>0 AND due_at <= ?",
            (child_id, now()),
        )
        level = cur.level(child["level_id"])

    quests = []
    for quest in g.daily_quests():
        value = tm.get(quest["metric"], 0)
        quests.append({**quest, "progress": min(value, quest["target"]), "done": value >= quest["target"]})

    weekly = []
    with tx() as conn:
        wm = _week_metrics(conn, child_id)
    for quest in g.WEEKLY_QUESTS:
        value = wm.get(quest["metric"], 0)
        weekly.append({**quest, "progress": min(value, quest["target"]), "done": value >= quest["target"]})

    xp = st["xp"]
    return {
        "child": {
            "id": child["id"],
            "name": child["name"],
            "age": child["age"],
            "avatar": child["avatar"],
            "daily_goal": child["daily_goal"],
            "level": {"id": level.id, "name": level.name, "cefr": level.cefr, "accent": level.accent},
        },
        "progress": {
            "xp": xp,
            "coins": st["coins"],
            "level": g.level_for_xp(xp),
            "garden": g.garden_for(st["garden_points"]),
            "mastery": mastery,
        },
        "habit": {
            "streak": st["streak_current"],
            "best": st["streak_best"],
            "freezes": st["freezes"],
            "today_minutes": tm["minutes"],
            "goal_minutes": child["daily_goal"],
            "goal_done": tm["minutes"] >= child["daily_goal"],
            "message": g.streak_message(st["streak_current"]),
            "intention": json.loads(intention["days_json"]) | {"cue": intention["cue"], "time": intention["time_of_day"]}
            if intention else None,
        },
        "today": tm,
        "quests": {"daily": quests, "weekly": weekly},
        "badges": [
            {"id": b.id, "name": b.name, "name_zh": b.name_zh, "emoji": b.emoji, "desc": b.desc,
             "earned": b.id in badges}
            for b in g.BADGES
        ],
        "review_due": due_count["n"] if due_count else 0,
    }


# ------------------------------------------------------------------ 组课
def _weak_items(conn: sqlite3.Connection, child_id: str, limit: int = 6) -> list[str]:
    rows = q(
        conn,
        "SELECT item_id FROM item_state WHERE child_id=? AND reps>0 AND (last_grade=0 OR lapses>0)"
        " ORDER BY lapses DESC, updated_at DESC LIMIT ?",
        (child_id, limit),
    )
    return [r["item_id"] for r in rows]


def _due_items(conn: sqlite3.Connection, child_id: str, limit: int = 20) -> list[str]:
    rows = q(
        conn,
        "SELECT item_id FROM item_state WHERE child_id=? AND reps>0 AND due_at <= ?"
        " ORDER BY due_at LIMIT ?",
        (child_id, now(), limit),
    )
    return [r["item_id"] for r in rows]


def _target_difficulty(conn: sqlite3.Connection, child_id: str) -> int:
    rows = q(
        conn,
        "SELECT correct FROM practice_events WHERE child_id=? ORDER BY id DESC LIMIT 20",
        (child_id,),
    )
    if len(rows) < 5:
        return 2
    acc = sum(r["correct"] for r in rows) / len(rows)
    if acc < 0.6:
        return 1
    if acc < 0.78:
        return 2
    if acc < 0.9:
        return 3
    return 4


def build_lesson(child_id: str, kind: str = "lesson") -> dict:
    child = get_child(child_id)
    with tx() as conn:
        due = _due_items(conn, child_id)
        weak = _weak_items(conn, child_id)
        target = _target_difficulty(conn, child_id)

    minutes = child["daily_goal"]
    count = 5 if minutes <= 8 else 8 if minutes <= 15 else 10
    review_fallback = False
    level = cur.level(child["level_id"])
    steps: list[dict] = []

    if kind == "review":
        # 复习课只练「到期」与「薄弱」项：不掺新内容，避免打乱记忆节奏
        ids = due + [w for w in weak if w not in due]
        picked = [cur.item(i) for i in ids]
        items = [i for i in picked if i][:3]
        if items:
            items.sort(key=lambda i: (abs(i.difficulty - max(1, target)) > 1, i.difficulty))
            count = len(items)
            steps = build_review_steps(items, level)
        else:
            # 没有到期项时退回常规课，并显式告诉客户端（而不是假装在复习）
            review_fallback = True
            items = pick_items(cur, child["level_id"], weak, due, count)
    else:
        items = pick_items(cur, child["level_id"], weak, due, count)
    # 难度对齐：把最接近目标难度的题排前面，形成「热身 → 主练」的坡度
    if not steps:
        items.sort(key=lambda i: (abs(i.difficulty - max(1, target)) > 1, i.difficulty))
    plan = review_plan() if steps else lesson_plan(items, level)
    return {
        "child_id": child_id,
        "level": {"id": level.id, "name": level.name, "cefr": level.cefr, "accent": level.accent},
        "target_difficulty": target,
        "estimated_minutes": minutes,
        "plan": plan,
        "items": [i.public(include_answer=False) | {"options": build_options(i, cur)}
                  for i in items],
        "review_count": len(due),
        "kind": kind,
        "review_fallback": review_fallback,
        "steps": steps,
    }


def start_session(child_id: str, kind: str = "lesson") -> dict:
    lesson = build_lesson(child_id, kind)
    sid = uuid.uuid4().hex
    with tx() as conn:
        conn.execute(
            "INSERT INTO sessions(id, child_id, level_id, kind, status, plan_json, started_at)"
            " VALUES (?,?,?,?,?,?,?)",
            (sid, child_id, lesson["level"]["id"], kind, "active", json.dumps(lesson), now()),
        )
    return {"session_id": sid, **lesson}


# ------------------------------------------------------------------ 作答
def _correctness(item: Item, response: str, mode: str) -> tuple[bool, dict]:
    norm = lambda s: re.sub(r"[^a-z0-9' ]", "", s.lower().replace("’", "'")).strip()
    target, got = norm(item.answer), norm(response)

    if mode == "speak":
        result = tutor.score_pronunciation(item.answer, response)
        return result["score"] >= 65, {"score": result["score"], "words": result["word_scores"], "tips": result["tips"]}

    if target == got:
        return True, {}
    # 允许一个词内的轻微拼写误差 / 复数等
    dist = sum(1 for a, b in zip(target.split(), got.split()) if a != b)
    if target.split() == got.split():
        return True, {}
    if len(target.split()) > 1 and dist <= 1 and abs(len(got) - len(target)) <= 2:
        return True, {"near_miss": True}
    return False, {}


def _tokens(text: str) -> list[str]:
    return re.sub(r"[^a-z0-9' ]", " ", text.lower().replace("’", "'")).split()


def _production_correct(item: Item, response: str) -> tuple[bool, dict]:
    """造句阶段用「宽容判定」：目标是敢产出，不是背标准答案。

    规则：句子里出现目标词（允许 apples/apple 这类词形变化），并且至少 3 个词。
    """
    toks = _tokens(response)
    target = _tokens(item.answer)
    if not toks or not target:
        return False, {"production": True, "has_target": False, "needs_full_sentence": True}
    key = target[0]
    stem = key[:4]
    hit = any(
        t == key or (len(t) >= 4 and len(key) >= 4 and (t.startswith(stem) or key.startswith(t[:4])))
        for t in toks
    )
    long_enough = len(toks) >= 3
    return (hit and long_enough), {
        "production": True,
        "has_target": hit,
        "needs_full_sentence": not long_enough,
    }


def answer(
    child_id: str,
    session_id: str,
    item_id: str,
    response: str,
    mode: str = "choice",
    latency_ms: int | None = None,
    hint_used: bool = False,
    step_id: str | None = None,
    client_event_id: str | None = None,
) -> dict:
    with tx() as conn:
        sess = q1(conn, "SELECT * FROM sessions WHERE id=? AND child_id=?", (session_id, child_id))
        if not sess:
            raise HTTPException(status_code=404, detail="学习会话不存在")
        if sess["status"] == "completed":
            raise HTTPException(status_code=409, detail="本节已结束")

        plan = json.loads(sess["plan_json"])
        step = None
        stage = "practice"
        if step_id:
            step = next((x for x in (plan.get("steps") or []) if x.get("step_id") == step_id), None)
            if not step:
                raise HTTPException(status_code=400, detail="这个复习步骤不在本节里")
            item_id = step.get("item_id") or item_id
            stage = step.get("stage") or "practice"
            mode = step.get("mode") or mode
        else:
            allowed = {i.get("id") for i in plan.get("items", []) if isinstance(i, dict)}
            if allowed and item_id not in allowed:
                raise HTTPException(status_code=400, detail="这道题不在本节的学习计划里")

        item = cur.item(item_id)
        if not item:
            raise HTTPException(status_code=404, detail="题目不存在")

        state = _state_row(conn, child_id)

        # 幂等：离线补传会重放同一条事件，绝不能重复计分
        if client_event_id:
            dup = q1(
                conn,
                "SELECT * FROM practice_events WHERE session_id=? AND client_event_id=?",
                (session_id, client_event_id),
            )
            if dup:
                return {
                    "correct": bool(dup["correct"]),
                    "expected": item.answer,
                    "zh": item.zh,
                    "emoji": item.emoji,
                    "xp": 0,
                    "replayed": True,
                    "stage": stage,
                    "message": "这条记录已经保存过了",
                    "growth_tip": "离线时做的题会在联网后自动同步，不会丢。",
                    "level": g.level_for_xp(state["xp"]),
                }

        # 次数上限按「步骤」计算：同一个词在重认/回忆/造句里各算一次机会
        if step_id:
            prior = q1(
                conn,
                "SELECT COUNT(*) AS n FROM practice_events WHERE session_id=? AND step_id=?",
                (session_id, step_id),
            )
        else:
            prior = q1(
                conn,
                "SELECT COUNT(*) AS n FROM practice_events WHERE child_id=? AND session_id=? AND item_id=?",
                (child_id, session_id, item_id),
            )
        attempts = prior["n"] if prior else 0
        if attempts >= settings.max_attempts_per_item:
            raise HTTPException(status_code=409, detail="这道题这节课已经练过啦，下一节再见")
        first_try = attempts == 0

        if stage == "produce":
            correct, extra = _production_correct(item, response)
            skill = "speaking"
        else:
            correct, extra = _correctness(item, response, mode)
            skill = "speaking" if mode == "speak" else (item.skills[0] if item.skills else "vocabulary")

        grade = grade_from_answer(correct, latency_ms, hint_used)
        if stage == "produce" and not correct and extra.get("has_target"):
            grade = max(grade, 1)  # 说出了目标词但句子不完整：给部分肯定，不打击

        card_row = q1(conn, "SELECT * FROM item_state WHERE child_id=? AND item_id=?", (child_id, item_id))
        card = Card(
            stability=card_row["stability"] if card_row else 0.0,
            difficulty=card_row["difficulty"] if card_row else 5.0,
            reps=card_row["reps"] if card_row else 0,
            lapses=card_row["lapses"] if card_row else 0,
            due_at=card_row["due_at"] if card_row else None,
            last_review_at=card_row["updated_at"] if card_row else None,
        )

        # 记忆排程只由「回忆」或常规练习推进：
        # 重认是热身，造句是迁移练习，两者都记事件、都给 XP，但不重复抬高稳定度。
        if stage in ("recognize", "produce"):
            new_card = None
        else:
            new_card = review(card, grade)
            conn.execute(
                "INSERT INTO item_state(child_id,item_id,stability,difficulty,reps,lapses,due_at,last_grade,updated_at)"
                " VALUES (?,?,?,?,?,?,?,?,?)"
                " ON CONFLICT(child_id,item_id) DO UPDATE SET stability=excluded.stability,"
                " difficulty=excluded.difficulty, reps=excluded.reps, lapses=excluded.lapses,"
                " due_at=excluded.due_at, last_grade=excluded.last_grade, updated_at=excluded.updated_at",
                (child_id, item_id, new_card.stability, new_card.difficulty, new_card.reps,
                 new_card.lapses, new_card.due_at, grade, now()),
            )

        gain = g.xp_for(g.AnswerOutcome(correct, latency_ms, hint_used, item.difficulty, skill), first_try)
        coins = g.coins_for(gain)
        conn.execute(
            "UPDATE child_state SET xp=xp+?, coins=coins+?, garden_points=garden_points+?,"
            " last_active_date=?, updated_at=? WHERE child_id=?",
            (gain, coins, g.garden_points_for(gain), today().isoformat(), now(), child_id),
        )
        conn.execute(
            "INSERT INTO practice_events(child_id,session_id,item_id,skill,correct,grade,latency_ms,"
            "hint_used,is_review,step_id,client_event_id,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (child_id, session_id, item_id, skill, int(correct), grade, latency_ms, int(hint_used),
             int(stage != "practice" or not card.is_new), step_id, client_event_id, now()),
        )
        conn.execute(
            "UPDATE sessions SET answered=answered+1, correct=correct+?, xp=xp+? WHERE id=?",
            (int(correct), gain, session_id),
        )
        new_xp = state["xp"] + gain
        new_badges = _award_badges(conn, child_id)

    if stage == "produce":
        if correct:
            message = "完整句子！这就是把「认识的词」变成「会用的词」。"
        elif extra.get("has_target"):
            message = f"目标词用对了，再补成完整句子试试，比如：{example_sentence(item)}"
        else:
            message = f"先用这个词造一个短句，比如：{example_sentence(item)}"
    elif stage == "recall":
        message = "能从记忆里取出来，才叫真的会。" if correct else "差一点点，看清正确说法，再闭眼想一遍。"
    elif stage == "recognize":
        message = "认出来了，接下来不看选项再试一次。" if correct else "没关系，先听一遍，再选一次。"
    else:
        message = (
            "Exactly! 说得很好。" if correct and not extra.get("near_miss")
            else "差一点点，这样说是对的：" if correct
            else "还没关系，先听一遍，再跟着说。"
        )

    feedback = {
        "correct": correct,
        "expected": item.answer,
        "zh": item.zh,
        "emoji": item.emoji,
        "xp": gain,
        "stage": stage,
        "replayed": False,
        "level": g.level_for_xp(new_xp),
        "message": message,
        "growth_tip": (
            "你刚才是「想出来」的，不是猜的——这叫检索练习，最能让记忆变牢。"
            if correct else "错误会让大脑标记这个词，下次更容易记住。"
        ),
        "new_badges": new_badges,
        **extra,
    }
    if stage == "produce":
        feedback["example"] = example_sentence(item)
    if mode != "speak":
        feedback["audio_text"] = item.answer
    return feedback


def _award_badges(conn: sqlite3.Connection, child_id: str) -> list[dict]:
    metrics = _badge_metrics(conn, child_id)
    owned = {b["badge_id"] for b in q(conn, "SELECT badge_id FROM badges WHERE child_id=?", (child_id,))}
    earned = []
    for badge in g.BADGES:
        if badge.id not in owned and badge.check(metrics):
            conn.execute("INSERT INTO badges(child_id,badge_id,earned_at) VALUES (?,?,?)",
                         (child_id, badge.id, now()))
            earned.append({"id": badge.id, "name": badge.name, "name_zh": badge.name_zh,
                           "emoji": badge.emoji, "desc": badge.desc})
    return earned


def _badge_metrics(conn: sqlite3.Connection, child_id: str) -> dict:
    lessons = q1(conn, "SELECT COUNT(*) AS n FROM sessions WHERE child_id=? AND kind='lesson' AND status='completed'", (child_id,))
    speaking = q1(conn, "SELECT COUNT(*) AS n FROM practice_events WHERE child_id=? AND skill='speaking' AND correct=1", (child_id,))
    phonics = q1(conn, "SELECT COUNT(*) AS n FROM practice_events WHERE child_id=? AND skill='phonics' AND correct=1", (child_id,))
    reviews = q1(conn, "SELECT COUNT(*) AS n FROM practice_events WHERE child_id=? AND correct=1", (child_id,))
    stories = q1(conn, "SELECT COUNT(*) AS n FROM stories WHERE child_id=?", (child_id,))
    questions = q1(conn, "SELECT COUNT(*) AS n FROM chat_messages WHERE child_id=? AND role='child'", (child_id,))
    st = _state_row(conn, child_id)
    mastered = q1(
        conn,
        "SELECT COUNT(*) AS n FROM item_state WHERE child_id=? AND reps>=? AND last_grade IN (2,3)",
        (child_id, MASTERY_REPS),
    )
    culture_items = [i.id for i in cur.units["u11-world"].items]
    cult_done = 0
    if culture_items:
        marks = ",".join("?" * len(culture_items))
        row = q1(
            conn,
            f"SELECT COUNT(*) AS n FROM item_state WHERE child_id=? AND item_id IN ({marks})"
            " AND reps>=? AND last_grade IN (2,3)",
            (child_id, *culture_items, MASTERY_REPS),
        )
        cult_done = 1 if row and row["n"] >= 6 else 0
    return {
        "lessons": lessons["n"] if lessons else 0,
        "speaking": speaking["n"] if speaking else 0,
        "phonics_correct": phonics["n"] if phonics else 0,
        "reviews": reviews["n"] if reviews else 0,
        "stories": stories["n"] if stories else 0,
        "questions": questions["n"] if questions else 0,
        "mastered_items": mastered["n"] if mastered else 0,
        "streak_best": st["streak_best"],
        "kindness": 0,
        "cultures_done": cult_done,
    }


def complete_session(child_id: str, session_id: str, minutes: float | None = None) -> dict:
    with tx() as conn:
        sess = q1(conn, "SELECT * FROM sessions WHERE id=? AND child_id=?", (session_id, child_id))
        if not sess:
            raise HTTPException(status_code=404, detail="学习会话不存在")
        already = sess["status"] == "completed"
        if already:
            return {"already_completed": True, "summary": json.loads(sess["plan_json"])}

        # 时长由客户端上报，必须夹紧：1 道题最多折算 1.5 分钟 + 1 分钟启动时间
        raw_minutes = minutes if minutes is not None else max(1.0, sess["answered"] * 0.5)
        cap = max(1.0, sess["answered"] * 1.5 + 1.0)
        used = round(min(max(1.0, float(raw_minutes)), cap), 1)
        bonus = g.XP_LESSON_COMPLETE if sess["answered"] >= 3 else 0
        st = _state_row(conn, child_id)
        freeze_used = False
        streak = {
            "streak_current": st["streak_current"],
            "streak_best": st["streak_best"],
            "freezes": st["freezes"],
            "last_goal_date": st["last_goal_date"],
        }
        if sess["answered"] >= 3:
            streak = g.update_streak(
                st["last_goal_date"], st["streak_current"], st["streak_best"], st["freezes"]
            )
            if streak["last_goal_date"] == today().isoformat() and st["last_goal_date"] != today().isoformat():
                bonus += g.XP_STREAK_BONUS

        conn.execute(
            "UPDATE sessions SET status='completed', completed_at=?, minutes=?, xp=xp+? WHERE id=?",
            (now(), used, bonus, session_id),
        )
        conn.execute(
            "UPDATE child_state SET xp=xp+?, coins=coins+?, garden_points=garden_points+?,"
            " streak_current=?, streak_best=?, freezes=?, last_goal_date=?, total_minutes=total_minutes+?,"
            " updated_at=? WHERE child_id=?",
            (bonus, g.coins_for(bonus), g.garden_points_for(bonus),
             streak["streak_current"], streak["streak_best"], streak["freezes"],
             streak["last_goal_date"], used, now(), child_id),
        )
        new_xp = st["xp"] + bonus
        badges = _award_badges(conn, child_id)
        accuracy = round(sess["correct"] / sess["answered"], 2) if sess["answered"] else 0
        tm = _today_metrics(conn, child_id)

    return {
        "session_id": session_id,
        "minutes": used,
        "answered": sess["answered"],
        "correct": sess["correct"],
        "accuracy": accuracy,
        "xp_earned": sess["xp"] + bonus,
        "streak": streak["streak_current"],
        "streak_message": g.streak_message(streak["streak_current"]),
        "freeze_used": streak.get("freeze_used", False),
        "goal_done": tm["minutes"] >= (get_child(child_id)["daily_goal"]),
        "reflect_prompt": _reflect_prompt(accuracy, sess["answered"]),
        "new_badges": badges,
        "level": g.level_for_xp(new_xp),
        "garden": g.garden_for(_state_row_open(child_id)["garden_points"]),
    }


def _state_row_open(child_id: str) -> dict:
    with tx() as conn:
        return _state_row(conn, child_id)


def _reflect_prompt(accuracy: float, answered: int) -> dict:
    """元认知复盘：不问「对了几道」，而问「你用了什么办法」。"""
    if answered == 0:
        return {"q": "今天想先听哪一句英语？", "en": "What would you like to listen to first?"}
    if accuracy >= 0.8:
        return {"q": "今天哪个词你觉得最有趣？为什么？", "en": "Which word felt most fun today? Why?"}
    if accuracy >= 0.5:
        return {"q": "哪一句你觉得最难？下次我们可以怎么练？", "en": "Which sentence was hard? How can we practice it?"}
    return {"q": "有难住你的地方吗？那不是失败，是大脑在长新路。", "en": "What felt tricky? That's your brain growing."}


# ------------------------------------------------------------------ 复习队列
def review_queue(child_id: str, limit: int = 12) -> dict:
    with tx() as conn:
        rows = q(conn, "SELECT * FROM item_state WHERE child_id=?", (child_id,))
        child = q1(conn, "SELECT * FROM children WHERE id=?", (child_id,))
    if not child:
        raise HTTPException(status_code=404, detail="找不到孩子档案")
    scored = []
    for r in rows:
        item = cur.item(r["item_id"])
        if not item:
            continue
        card = Card(
            stability=r["stability"],
            difficulty=r["difficulty"],
            reps=r["reps"],
            lapses=r["lapses"],
            due_at=r["due_at"],
            last_review_at=r["updated_at"],
        )
        scored.append((priority(card), item))
    scored.sort(key=lambda x: x[0], reverse=True)
    return {
        "count": len(scored),
        "items": [i.public() | {"options": build_options(i, cur), "due": True} for _, i in scored[:limit]],
    }


# ------------------------------------------------------------------ 导师
def _chat_turns_today(conn: sqlite3.Connection, child_id: str) -> int:
    row = q1(
        conn,
        "SELECT COUNT(*) AS n FROM chat_messages WHERE child_id=? AND role='child'"
        " AND substr(created_at,1,10)=?",
        (child_id, today().isoformat()),
    )
    return row["n"] if row else 0


def _assert_chat_allowed(conn: sqlite3.Connection, child_id: str) -> None:
    """每日对话上限的唯一判定点。

    之前在线与离线两条路径各自实现，导致 `chat_async`（真实 API 走这条）
    漏掉了限额——既是成本漏洞，也让「不无限陪伴」的产品承诺失效。
    现在限额来自套餐（billing），免费 8 轮 / Plus 40 / Family 120。
    """
    try:
        billing.enforce_child(child_id, "chat", conn)
    except billing.QuotaExceeded as exc:
        raise HTTPException(status_code=402, detail=exc.payload)


def chat(child_id: str, message: str) -> dict:
    child = get_child(child_id)
    level = cur.level(child["level_id"])
    with tx() as conn:
        history = q(
            conn,
            "SELECT role, content FROM chat_messages WHERE child_id=? ORDER BY id DESC LIMIT 8",
            (child_id,),
        )
        _assert_chat_allowed(conn, child_id)
        conn.execute(
            "INSERT INTO chat_messages(child_id, role, content, created_at) VALUES (?,?,?,?)",
            (child_id, "child", message[:600], now()),
        )
    turn = tutor.offline_turn(child["name"], level, message, history)
    with tx() as conn:
        conn.execute(
            "INSERT INTO chat_messages(child_id, role, content, created_at) VALUES (?,?,?,?)",
            (child_id, "tutor", turn.reply, now()),
        )
    return {
        "child_name": child["name"],
        "level": level.cefr,
        **turn.as_dict(),
        "history": list(reversed(history)),
        "safety": {"filtered": True, "policy": "kids-safe-v1"},
    }


async def chat_async(child_id: str, message: str) -> dict:
    """在线 LLM 优先，失败自动回落离线引擎（可用性优先）。"""
    child = get_child(child_id)
    level = cur.level(child["level_id"])
    with tx() as conn:
        history = q(conn, "SELECT role, content FROM chat_messages WHERE child_id=? ORDER BY id DESC LIMIT 6", (child_id,))
        _assert_chat_allowed(conn, child_id)
        conn.execute(
            "INSERT INTO chat_messages(child_id, role, content, created_at) VALUES (?,?,?,?)",
            (child_id, "child", message[:600], now()),
        )
    turn = await tutor.llm_turn(child["name"], child["age"], level, message, history)
    if turn is None:
        turn = tutor.offline_turn(child["name"], level, message, history)
    with tx() as conn:
        conn.execute(
            "INSERT INTO chat_messages(child_id, role, content, created_at) VALUES (?,?,?,?)",
            (child_id, "tutor", turn.reply, now()),
        )
        conn.execute("UPDATE child_state SET last_active_date=?, updated_at=? WHERE child_id=?",
                     (today().isoformat(), now(), child_id))
    return {"child_name": child["name"], "level": level.cefr, **turn.as_dict(),
            "safety": {"filtered": True, "policy": "kids-safe-v1"}}


STORY_XP_CORRECT = 8
STORY_XP_ATTEMPT = 3


def story_list(child_id: str) -> dict:
    """故事书架：当前级别的故事 + 读过没有（免费、不限次）。"""
    child = get_child(child_id)
    level = _child_level(child)
    with tx() as conn:
        rows = q(
            conn,
            "SELECT story_id, correct, day FROM story_events WHERE child_id=? ORDER BY day DESC",
            (child_id,),
        )
    done = {r["story_id"]: r for r in rows}
    stories = [
        {
            **st.summary(),
            "done": st.id in done,
            "correct": bool(done[st.id]["correct"]) if st.id in done else None,
        }
        for st in story_library.for_level(level.id)
    ]
    return {
        "level": level.id,
        "cefr": level.cefr,
        "total": len(stories),
        "done": sum(1 for s in stories if s["done"]),
        "themes": story_library.themes_for(level.id),
        "stories": stories,
    }


def story_get(child_id: str, story_id: str) -> dict:
    child = get_child(child_id)
    level = _child_level(child)
    st = story_library.get(story_id)
    if not st:
        raise HTTPException(status_code=404, detail="找不到这篇故事")
    if st.level != level.id:
        raise HTTPException(status_code=404, detail="这篇故事不在孩子当前级别")
    with tx() as conn:
        prev = q1(
            conn,
            "SELECT correct FROM story_events WHERE child_id=? AND story_id=? ORDER BY day DESC LIMIT 1",
            (child_id, story_id),
        )
    return {**st.full(), "done": bool(prev), "correct": bool(prev["correct"]) if prev else None}


def story_answer(child_id: str, story_id: str, response: str) -> dict:
    child = get_child(child_id)
    level = _child_level(child)
    st = story_library.get(story_id)
    if not st or st.level != level.id:
        raise HTTPException(status_code=404, detail="这篇故事不在孩子当前级别")
    question = st.questions[0]
    day = today().isoformat()
    with tx() as conn:
        prev = q1(
            conn,
            "SELECT correct FROM story_events WHERE child_id=? AND story_id=? AND day=?",
            (child_id, story_id, day),
        )
        if prev:
            return {
                "correct": bool(prev["correct"]),
                "answer": question.answer,
                "explain_zh": question.explain_zh,
                "xp": 0,
                "already_done": True,
            }
        correct = (response or "").strip().lower() == question.answer.lower()
        gain = STORY_XP_CORRECT if correct else STORY_XP_ATTEMPT
        conn.execute(
            "INSERT INTO story_events(child_id,story_id,day,correct,created_at) VALUES (?,?,?,?,?)",
            (child_id, story_id, day, int(correct), now()),
        )
        conn.execute(
            "UPDATE child_state SET xp=xp+?, coins=coins+?, garden_points=garden_points+?,"
            " last_active_date=?, updated_at=? WHERE child_id=?",
            (gain, g.coins_for(gain), g.garden_points_for(gain), day, now(), child_id),
        )
        state = _state_row(conn, child_id)
        new_badges = _award_badges(conn, child_id)
    return {
        "correct": correct,
        "answer": question.answer,
        "explain_zh": question.explain_zh,
        "xp": gain,
        "already_done": False,
        "level": g.level_for_xp(state["xp"]),
        "new_badges": new_badges,
    }


async def story(child_id: str, theme: str = "adventure") -> dict:
    """「让小芽讲一个新故事」：有模型用模型写，没有就从库里挑一篇没读过的。

    两条路径返回同一套字段（title/paragraphs/glossary/questions），前端无需分支。
    """
    try:
        billing.enforce_child(child_id, "story")
    except billing.QuotaExceeded as exc:
        raise HTTPException(status_code=402, detail=exc.payload)
    child = get_child(child_id)
    level = cur.level(child["level_id"])
    theme = theme if theme in story_library.THEMES else "adventure"

    generated = await tutor.llm_story(child["name"], child["age"], level, theme)
    if generated:
        sid = uuid.uuid4().hex
        text = "\n\n".join(generated["paragraphs"])
        with tx() as conn:
            conn.execute(
                "INSERT INTO stories(id, child_id, theme, level_id, content, created_at) VALUES (?,?,?,?,?,?)",
                (sid, child_id, theme, level.id, text, now()),
            )
            conn.execute(
                "UPDATE child_state SET last_active_date=?, updated_at=? WHERE child_id=?",
                (today().isoformat(), now(), child_id),
            )
        return {
            "id": sid,
            "source": "llm",
            "theme": theme,
            "title": generated["title"],
            "title_zh": generated["title_zh"],
            "paragraphs": generated["paragraphs"],
            "text": text,
            "glossary": generated["glossary"],
            "questions": [
                {k: v for k, v in qq.items() if k != "answer_index"}
                for qq in generated["questions"]
            ],
            "talk": generated["talk"],
            "read_minutes": max(2, len(text.split()) // 60),
            "followups": [
                "Which part was your favorite?",
                "What would you do next?",
                "Can you draw the little friend?",
            ],
        }

    # 没有模型：从库里挑一篇没读过的（与主题匹配优先），保证孩子每天都有新故事
    with tx() as conn:
        read_ids = {
            r["story_id"]
            for r in q(conn, "SELECT DISTINCT story_id FROM story_events WHERE child_id=?", (child_id,))
        }
    pool = story_library.for_level(level.id, theme) or story_library.for_level(level.id)
    unread = [st for st in pool if st.id not in read_ids] or pool
    pick = unread[0] if unread else pool[0]
    # 点播记录也落库：配额按「每天点了几个新故事」算，而不是按「模型写了几个」
    record_id = uuid.uuid4().hex
    with tx() as conn:
        conn.execute(
            "INSERT INTO stories(id, child_id, theme, level_id, content, created_at) VALUES (?,?,?,?,?,?)",
            (record_id, child_id, pick.theme, level.id, pick.text, now()),
        )
        conn.execute(
            "UPDATE child_state SET last_active_date=?, updated_at=? WHERE child_id=?",
            (today().isoformat(), now(), child_id),
        )
    return {
        "id": pick.id,
        "record_id": record_id,
        "story_id": pick.id,
        "source": "library",
        "theme": pick.theme,
        "title": pick.title,
        "title_zh": pick.title_zh,
        "paragraphs": list(pick.paragraphs),
        "text": pick.text,
        "glossary": list(pick.glossary),
        "questions": [qq.public() for qq in pick.questions],
        "talk": pick.talk,
        "read_minutes": pick.minutes,
        "followups": [
            "Which part was your favorite?",
            "What would you do next?",
            "Can you draw the little friend?",
        ],
    }


def daily_card(child_id: str) -> dict:
    child = get_child(child_id)
    return tutor.daily_card(cur.level(child["level_id"]))


# ------------------------------------------------------------------ 习惯
def set_intention(child_id: str, cue: str, time_of_day: str, days: list[int]) -> dict:
    """实施意图（implementation intention）：如果-那么计划，习惯研究里最有效的单体干预之一。"""
    payload = {"cue": cue[:80], "time": time_of_day, "days": days[:7]}
    with tx() as conn:
        conn.execute(
            "INSERT INTO intentions(child_id, cue, time_of_day, days_json, created_at) VALUES (?,?,?,?,?)"
            " ON CONFLICT(child_id) DO UPDATE SET cue=excluded.cue, time_of_day=excluded.time_of_day,"
            " days_json=excluded.days_json",
            (child_id, payload["cue"], payload["time"], json.dumps(payload), now()),
        )
    return payload


# ------------------------------------------------------------------ 家长
def parent_overview(family_id: str) -> dict:
    kids = list_children(family_id)
    out = []
    for child in kids:
        state = me_state(child["id"])
        with tx() as conn:
            wm = _week_metrics(conn, child["id"])
            weak = _weak_items(conn, child["id"], 5)
        out.append({
            "child": state["child"],
            "habit": state["habit"],
            "today": state["today"],
            "week": wm,
            "mastery": state["progress"]["mastery"],
            "weak_items": [cur.item(i).public(include_answer=True) for i in weak if cur.item(i)],
            "badges_earned": sum(1 for b in state["badges"] if b["earned"]),
            "review_due": state["review_due"],
        })
    return {"family_id": family_id, "children": out}


def weekly_report(child_id: str) -> dict:
    child = get_child(child_id)
    with tx() as conn:
        wm = _week_metrics(conn, child_id)
        mastery = _mastery(conn, child_id, child["level_id"])
        weak = _weak_items(conn, child_id, 3)
        st = _state_row(conn, child_id)
        chats = q(
            conn,
            "SELECT content FROM chat_messages WHERE child_id=? AND role='child'"
            " ORDER BY id DESC LIMIT 20",
            (child_id,),
        )
        speaking = _speaking_trend(conn, child_id)
    week = f"{today().isocalendar()[0]}-W{today().isocalendar()[1]}"
    level = cur.level(child["level_id"])
    weak_words = [cur.item(i).text for i in weak if cur.item(i)]

    highlights = []
    if wm["days"] >= 4:
        highlights.append(f"本周学习 {wm['days']} 天，节奏已经稳定。")
    if wm["speaking"] >= 10:
        highlights.append(f"开口 {wm['speaking']} 句，这是最难的一步。")
    if mastery["mastered"]:
        highlights.append(f"已稳定掌握 {mastery['mastered']} 个表达（CEFR {level.cefr} 路径）。")
    if not highlights:
        highlights.append("这周是轻量周，保持 1 分钟也算数——连续性比强度更重要。")

    return {
        "child_id": child_id,
        "child_name": child["name"],
        "week": week,
        "summary": {
            "days": wm["days"],
            "minutes": wm["minutes"],
            "accuracy": wm["accuracy"],
            "speaking": wm["speaking"],
            "stories": wm["stories"],
            "streak": st["streak_current"],
            "best_streak": st["streak_best"],
        },
        "mastery": mastery,
        "highlights": highlights,
        "watch": (
            [f"这几个月还没稳的词：{', '.join(weak_words)}。建议在家用实物指认，不要考试式提问。"]
            if weak_words else ["没有明显薄弱项，继续保持。"]
        ),
        "home_activity": _home_activity(weak_words, child["age"]),
        "speaking": speaking,
        "questions_asked": len(chats),
        "ai_note": "本报告由规则引擎生成，未使用孩子的自由对话原文做训练；对话仅用于当轮教学。",
    }


def _home_activity(weak: list[str], age: int) -> str:
    if not weak:
        return "睡前用英语说一件今天开心的事，家长只需要回应 'Tell me more'。"
    word = weak[0]
    if age <= 5:
        return f"把 \"{word}\" 变成游戏：在家里找到 3 个和它有关的东西，每次都说出这个词。每次 1 分钟。"
    if age <= 8:
        return f"和孩子轮流用 \"{word}\" 造句，说不出来可以换一个词，但要说出完整句子。"
    return f"请孩子当小老师，用 \"{word}\" 教你一句英语，并解释给你听——输出是最好的复习。"


# ------------------------------------------------------------------ 解码读物
READER_XP_CORRECT = 10
READER_XP_ATTEMPT = 4


def _child_level(child: dict):
    return cur.level(child["level_id"])


def reader_list(child_id: str) -> dict:
    """当前级别有哪些读物、读过没有。读完的题按天幂等，不重复加 XP。"""
    child = get_child(child_id)
    level = _child_level(child)
    with tx() as conn:
        rows = q(
            conn,
            "SELECT unit_id, correct, day FROM reader_events WHERE child_id=? ORDER BY day DESC",
            (child_id,),
        )
    done = {r["unit_id"]: r for r in rows}
    readers = [
        {
            "unit_id": unit.id,
            "title": reader.title,
            "title_zh": reader.title_zh,
            "word_count": reader.word_count,
            "minutes": reader.minutes,
            "done": unit.id in done,
            "correct": bool(done[unit.id]["correct"]) if unit.id in done else None,
        }
        for unit, reader in cur.readers(level.id)
    ]
    return {"level": level.id, "cefr": level.cefr, "readers": readers, "done": len(done)}


def reader_get(child_id: str, unit_id: str) -> dict:
    child = get_child(child_id)
    level = _child_level(child)
    if unit_id not in {u.id for u in level.units}:
        raise HTTPException(status_code=404, detail="这篇读物不在孩子当前级别")
    reader = cur.reader(unit_id)
    if not reader:
        raise HTTPException(status_code=404, detail="这个单元还没有读物")
    with tx() as conn:
        prev = q1(
            conn,
            "SELECT correct FROM reader_events WHERE child_id=? AND unit_id=? ORDER BY day DESC LIMIT 1",
            (child_id, unit_id),
        )
    return {
        "unit_id": unit_id,
        "unit_title": cur.units[unit_id].title,
        "done": bool(prev),
        "correct": bool(prev["correct"]) if prev else None,
        **reader.public(),
    }


def reader_answer(child_id: str, unit_id: str, response: str) -> dict:
    child = get_child(child_id)
    level = _child_level(child)
    if unit_id not in {u.id for u in level.units}:
        raise HTTPException(status_code=404, detail="这篇读物不在孩子当前级别")
    reader = cur.reader(unit_id)
    if not reader or not reader.question:
        raise HTTPException(status_code=404, detail="这个单元还没有读物")

    day = today().isoformat()
    with tx() as conn:
        prev = q1(
            conn,
            "SELECT correct FROM reader_events WHERE child_id=? AND unit_id=? AND day=?",
            (child_id, unit_id, day),
        )
        if prev:
            return {
                "correct": bool(prev["correct"]),
                "answer": reader.answer,
                "explain_zh": reader.question.explain_zh,
                "xp": 0,
                "already_done": True,
            }

        correct = reader.check(response or "")
        gain = READER_XP_CORRECT if correct else READER_XP_ATTEMPT
        conn.execute(
            "INSERT INTO reader_events(child_id,unit_id,day,correct,created_at) VALUES (?,?,?,?,?)",
            (child_id, unit_id, day, int(correct), now()),
        )
        conn.execute(
            "UPDATE child_state SET xp=xp+?, coins=coins+?, garden_points=garden_points+?,"
            " last_active_date=?, updated_at=? WHERE child_id=?",
            (gain, g.coins_for(gain), g.garden_points_for(gain), day, now(), child_id),
        )
        state = _state_row(conn, child_id)
        new_badges = _award_badges(conn, child_id)

    return {
        "correct": correct,
        "answer": reader.answer,
        "explain_zh": reader.question.explain_zh,
        "xp": gain,
        "already_done": False,
        "level": g.level_for_xp(state["xp"]),
        "new_badges": new_badges,
    }


# ------------------------------------------------------------------ 口语样本与趋势
def record_speech(child_id: str, target: str, result: dict) -> None:
    """把音素级评测结果落库，供家长报告看趋势（不保存音频，只保存分数）。"""
    score = int(result.get("score") or 0)
    phonemes = [p for p in (result.get("phonemes") or []) if isinstance(p, dict)][:40]
    with tx() as conn:
        conn.execute(
            "INSERT INTO speech_samples(child_id,item_id,score,phonemes_json,created_at) VALUES (?,?,?,?,?)",
            (child_id, (target or "")[:64], score, json.dumps(phonemes, ensure_ascii=False), now()),
        )


def _speaking_trend(conn: sqlite3.Connection, child_id: str, days: int = 14) -> dict:
    start = (today() - timedelta(days=days - 1)).isoformat()
    rows = q(
        conn,
        "SELECT score, phonemes_json, substr(created_at,1,10) AS day FROM speech_samples"
        " WHERE child_id=? AND substr(created_at,1,10) >= ? ORDER BY id",
        (child_id, start),
    )
    if not rows:
        return {"samples": 0, "avg_score": None, "trend": [], "weak_phonemes": [], "hint": None}

    by_day: dict[str, list[int]] = {}
    weak: dict[str, list[int]] = {}
    for row in rows:
        by_day.setdefault(row["day"], []).append(int(row["score"]))
        try:
            for p in json.loads(row["phonemes_json"] or "[]"):
                ph = str(p.get("phoneme", ""))[:8]
                sc = int(p.get("score") or 0)
                if ph and sc < 75:
                    weak.setdefault(ph, []).append(sc)
        except (ValueError, TypeError):
            continue

    trend = [
        {"day": d, "avg": round(sum(v) / len(v))}
        for d, v in sorted(by_day.items())
    ]
    weak_top = sorted(
        ({"phoneme": ph, "samples": len(v), "avg": round(sum(v) / len(v))} for ph, v in weak.items()),
        key=lambda x: (-x["samples"], x["avg"]),
    )[:3]
    avg = round(sum(int(r["score"]) for r in rows) / len(rows))
    hint = (
        f"最近 {len(rows)} 次开口平均 {avg} 分，最需要练的是 {weak_top[0]['phoneme']} 音。"
        if weak_top else f"最近 {len(rows)} 次开口平均 {avg} 分，发音稳定。"
    )
    return {
        "samples": len(rows),
        "avg_score": avg,
        "trend": trend,
        "weak_phonemes": weak_top,
        "hint": hint,
    }


# ------------------------------------------------------------------ 合规：导出 / 删除
def export_child(child_id: str) -> dict:
    """家长可以随时导出孩子的全部数据（可携带权 / 透明性）。"""
    child = get_child(child_id)
    with tx() as conn:
        events = q(conn, "SELECT * FROM practice_events WHERE child_id=? ORDER BY id", (child_id,))
        sessions = q(conn, "SELECT * FROM sessions WHERE child_id=? ORDER BY started_at", (child_id,))
        items = q(conn, "SELECT * FROM item_state WHERE child_id=?", (child_id,))
        badges = q(conn, "SELECT * FROM badges WHERE child_id=?", (child_id,))
        readers = q(conn, "SELECT unit_id, day, correct FROM reader_events WHERE child_id=?", (child_id,))
        speech = q(conn, "SELECT item_id, score, phonemes_json, created_at FROM speech_samples WHERE child_id=?", (child_id,))
        chats = q(conn, "SELECT role, content, created_at FROM chat_messages WHERE child_id=? ORDER BY id", (child_id,))
        state = q1(conn, "SELECT * FROM child_state WHERE child_id=?", (child_id,))
        intention = q1(conn, "SELECT cue, time_of_day, days_json FROM intentions WHERE child_id=?", (child_id,))
    return {
        "exported_at": now(),
        "child": {k: child.get(k) for k in ("id", "name", "age", "level_id", "daily_goal", "avatar", "consent_at", "created_at")},
        "state": state,
        "sessions": sessions,
        "practice_events": events,
        "item_state": items,
        "badges": badges,
        "reader_events": readers,
        "speech_samples": speech,
        "chat_messages": chats,
        "intention": intention,
        "note": "导出的内容只包含学习数据；不包含音频与设备信息。",
    }


def delete_child(child_id: str) -> dict:
    """彻底删除：所有关联表一起清掉，返回删除了多少行，便于家长确认。"""
    child = get_child(child_id)
    tables = (
        "practice_events", "sessions", "item_state", "badges",
        "reader_events", "speech_samples", "chat_messages", "intentions",
        "child_state", "children",
    )
    deleted = {}
    with tx() as conn:
        for table in tables:
            cur_ = conn.execute(f"DELETE FROM {table} WHERE {'id' if table == 'children' else 'child_id'}=?", (child_id,))
            deleted[table] = cur_.rowcount
    return {"deleted": True, "child": child["name"], "rows": deleted}
