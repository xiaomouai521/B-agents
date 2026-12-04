"""游戏化与习惯引擎（纯函数，便于单测与复用）。

三条设计红线，对应调研里 Duolingo 被批评的问题：
1. **地板而非天花板**：连续天数只要求「完成 1 个小节」，不要求满额；
   满额是加分项。习惯要低到「最差的一天也能做到」。
2. **不惩罚、不羞辱**：断签不清零最佳记录，不扣经验/金币；每周 1 次自动
   「补签」让孩子学会「中断不是失败」，这也是成长型思维的行为版本。
3. **奖励学习行为本身**：XP 与正确率、检索难度、开口次数挂钩，
   与「停留时长」解耦——避免为了刷时长而空转。
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Callable

XP_PER_CORRECT = {1: 6, 2: 8, 3: 10, 4: 12, 5: 14}
XP_FIRST_TRY_BONUS = 4
XP_SPEAKING_BONUS = 4
XP_LESSON_COMPLETE = 20
XP_STREAK_BONUS = 8          # 每日首次达标
COINS_PER_XP = 0.4
GARDEN_PER_XP = 0.6

GARDEN_STAGES = [
    (0, "seed", "种子", "🌰"),
    (120, "sprout", "发芽", "🌱"),
    (300, "leaves", "长叶", "🌿"),
    (560, "bud", "花苞", "🌷"),
    (900, "bloom", "开花", "🌻"),
    (1360, "tree", "小树", "🌳"),
    (1900, "forest", "小小森林", "🌲"),
]


def level_for_xp(xp: int) -> dict:
    """段位用「成长阶段」而不是排行榜名次——不做孩子之间的横向比较。"""
    thresholds = [(0, "Seedling", "小种子"), (120, "Sprout", "小芽"),
                  (320, "Explorer", "探索者"), (640, "Storyteller", "故事家"),
                  (1100, "Pathfinder", "远行者"), (1800, "Trailblazer", "开拓者"),
                  (2800, "Mentor", "小老师")]
    idx = 0
    for i, (need, _, _) in enumerate(thresholds):
        if xp >= need:
            idx = i
    cur = thresholds[idx]
    nxt = thresholds[idx + 1] if idx + 1 < len(thresholds) else None
    return {
        "index": idx,
        "name": cur[1],
        "name_zh": cur[2],
        "xp": xp,
        "next_at": nxt[0] if nxt else None,
        "next_name": nxt[1] if nxt else None,
        "progress": 1.0 if not nxt else round((xp - cur[0]) / (nxt[0] - cur[0]), 3),
    }


def garden_for(points: int) -> dict:
    stage = GARDEN_STAGES[0]
    for need, key, label, emoji in GARDEN_STAGES:
        if points >= need:
            stage = (need, key, label, emoji)
    idx = GARDEN_STAGES.index(stage)
    nxt = GARDEN_STAGES[idx + 1] if idx + 1 < len(GARDEN_STAGES) else None
    return {
        "points": points,
        "stage": stage[1],
        "label": stage[2],
        "emoji": stage[3],
        "next_at": nxt[0] if nxt else None,
        "progress": 1.0 if not nxt else round((points - stage[0]) / (nxt[0] - stage[0]), 3),
    }


@dataclass
class AnswerOutcome:
    correct: bool
    latency_ms: int | None
    hint_used: bool
    difficulty: int
    skill: str


def xp_for(outcome: AnswerOutcome, first_try: bool) -> int:
    if not outcome.correct:
        return 1                      # 尝试本身有价值，但远低于答对
    base = XP_PER_CORRECT.get(outcome.difficulty, 8)
    bonus = XP_FIRST_TRY_BONUS if first_try else 0
    speak = XP_SPEAKING_BONUS if outcome.skill == "speaking" else 0
    return base + bonus + speak


def coins_for(xp: int) -> int:
    return int(round(xp * COINS_PER_XP))


def garden_points_for(xp: int) -> int:
    return int(round(xp * GARDEN_PER_XP))


# ---------------------------------------------------------------- 连续天数
def _d(value: str) -> date:
    return date.fromisoformat(value)


def update_streak(
    last_goal_date: str | None,
    current: int,
    best: int,
    freezes: int,
    today: date | None = None,
) -> dict:
    """今日达成目标后调用。返回新的 streak 状态。

    - 昨天达成 → +1
    - 今天已达成 → 不变
    - 断签 1 天且有冻结 → 自动消耗 1 个冻结，保留连续（不通知式惩罚）
    - 断签 > 1 天 → 重置为 1，但最佳记录保留
    """
    today = today or datetime.now(timezone.utc).date()
    if last_goal_date:
        last = _d(last_goal_date)
        gap = (today - last).days
        if gap == 0:
            return {"streak_current": current or 1, "streak_best": max(best, current or 1),
                    "freezes": freezes, "last_goal_date": today.isoformat(), "freeze_used": False}
        if gap == 1:
            cur = (current or 0) + 1
        elif gap == 2 and freezes > 0:
            freezes -= 1
            cur = (current or 0) + 1
            best = max(best, cur)
            return {"streak_current": cur, "streak_best": best, "freezes": freezes,
                    "last_goal_date": today.isoformat(), "freeze_used": True}
        else:
            cur = 1
    else:
        cur = 1
    return {
        "streak_current": cur,
        "streak_best": max(best, cur),
        "freezes": freezes,
        "last_goal_date": today.isoformat(),
        "freeze_used": False,
    }


def weekly_freeze_allowance(plan: str = "free") -> int:
    return {"free": 1, "plus": 2, "family": 2}.get(plan, 1)


# ---------------------------------------------------------------- 徽章
@dataclass
class Badge:
    id: str
    name: str
    name_zh: str
    emoji: str
    desc: str
    check: Callable[[dict], bool]


BADGES: list[Badge] = [
    Badge("first_step", "First Step", "第一步", "👣", "完成第一节英语课", lambda m: m["lessons"] >= 1),
    Badge("brave_speaker", "Brave Speaker", "勇敢开口", "🎤", "完成 5 次开口练习", lambda m: m["speaking"] >= 5),
    Badge("word_collector", "Word Collector", "单词收藏家", "🧺", "掌握 20 个词", lambda m: m["mastered_items"] >= 20),
    Badge("phonics_detective", "Phonics Detective", "拼读侦探", "🔍", "拼读正确 10 次", lambda m: m["phonics_correct"] >= 10),
    Badge("week_streak", "Seven Days", "坚持七天", "🔥", "连续学习 7 天", lambda m: m["streak_best"] >= 7),
    Badge("storyteller", "Storyteller", "讲故事的人", "📖", "完成 3 次故事创作", lambda m: m["stories"] >= 3),
    Badge("curious_mind", "Curious Mind", "好奇宝宝", "💡", "向 AI 导师提问 10 次", lambda m: m["questions"] >= 10),
    Badge("helper", "Kind Helper", "暖心帮手", "🤝", "完成 3 次同伴互助任务", lambda m: m["kindness"] >= 3),
    Badge("review_hero", "Review Hero", "复习达人", "🔁", "完成 50 次间隔复习", lambda m: m["reviews"] >= 50),
    Badge("global_friend", "Global Friend", "世界朋友", "🌏", "学完「你好，世界」单元", lambda m: m["cultures_done"] >= 1),
]

# ---------------------------------------------------------------- 任务
DAILY_QUESTS = [
    {"id": "q-speak3", "title": "说出 3 句英语", "title_en": "Say 3 sentences", "emoji": "🗣️", "target": 3, "metric": "speaking"},
    {"id": "q-review", "title": "复习 5 张旧卡", "title_en": "Review 5 cards", "emoji": "🔁", "target": 5, "metric": "reviews"},
    {"id": "q-new", "title": "解锁 1 个新词", "title_en": "Learn 1 new word", "emoji": "✨", "target": 1, "metric": "new_items"},
    {"id": "q-ask", "title": "问 AI 导师 1 个问题", "title_en": "Ask the AI tutor", "emoji": "💬", "target": 1, "metric": "questions"},
    {"id": "q-polite", "title": "用 please 说一句话", "title_en": "Use 'please'", "emoji": "🙏", "target": 1, "metric": "politeness"},
]

WEEKLY_QUESTS = [
    {"id": "w-days", "title": "本周学习 5 天", "title_en": "Learn 5 days", "emoji": "📅", "target": 5, "metric": "days"},
    {"id": "w-story", "title": "听完 2 个故事", "title_en": "Finish 2 stories", "emoji": "📚", "target": 2, "metric": "stories"},
    {"id": "w-speak", "title": "开口 30 句", "title_en": "Speak 30 sentences", "emoji": "🎈", "target": 30, "metric": "speaking"},
]


def daily_quests(day: date | None = None) -> list[dict]:
    """按日期确定性地抽 3 个任务：孩子每天看到的任务稳定，且保留选择感。"""
    day = day or datetime.now(timezone.utc).date()
    seed = day.toordinal()
    pool = DAILY_QUESTS[:]
    picked = []
    for i in range(3):
        idx = (seed * (i + 3) + i * 7) % len(pool)
        picked.append(pool.pop(idx))
    return picked


def streak_message(streak: int) -> str:
    if streak == 0:
        return "今天从 1 分钟开始就很好。"
    if streak < 3:
        return f"已经连续 {streak} 天了，你在建立自己的节奏。"
    if streak < 7:
        return f"{streak} 天！大脑正在把这些词变成「不用想就说得出来」。"
    return f"{streak} 天，你不是在完成任务，你是在成为一个会说英语的人。"
