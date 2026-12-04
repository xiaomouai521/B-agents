import pytest

from app import srs
from app.tutor import score_pronunciation


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_health(client):
    r = client.get("/api/v1/health")
    assert r.status_code < 400 and r.json()["ok"] is True


def test_content_matches_age(client):
    data = client.get("/api/v1/content", params={"age": 4}).json()
    assert data["current"]["cefr"] == "Pre-A1"
    assert data["current"]["units"][0]["can_do"].startswith("I can")
    assert len(data["levels"]) == 3


def test_family_pin_required(client, family):
    r = client.post("/api/v1/auth/login", json={"code": family["family_code"], "pin": "0000"})
    assert r.status_code == 401
    ok = client.post("/api/v1/auth/login", json={"code": family["family_code"], "pin": "1234"})
    assert ok.status_code < 400 and ok.json()["token"]


def test_child_cannot_access_parent_area(client, child):
    r = client.get("/api/v1/parent/overview", headers=auth(child["token"]))
    assert r.status_code == 403


def test_lesson_flow_earns_xp_and_streak(client, child):
    headers = auth(child["token"])
    me = client.get("/api/v1/me", headers=headers).json()
    assert me["progress"]["xp"] == 0
    assert me["habit"]["streak"] == 0

    start = client.post("/api/v1/lesson/start", headers=headers).json()
    sid = start["session_id"]
    assert len(start["items"]) >= 5
    assert start["plan"][0]["phase"] == "connect"

    xp_gained = 0
    for item in start["items"]:
        res = client.post(
            f"/api/v1/lesson/{sid}/answer",
            headers=headers,
            json={"item_id": item["id"], "response": item["answer"], "mode": "choice", "latency_ms": 2500},
        )
        assert res.status_code == 200, res.text
        body = res.json()
        assert body["correct"] is True
        xp_gained += body["xp"]

    done = client.post(f"/api/v1/lesson/{sid}/complete", headers=headers, json={"minutes": 12}).json()
    assert done["goal_done"] is True
    assert done["streak"] == 1
    assert done["new_badges"], "第一节课应解锁「第一步」徽章"

    me = client.get("/api/v1/me", headers=headers).json()
    assert me["progress"]["xp"] >= xp_gained
    assert me["habit"]["streak"] == 1
    assert me["progress"]["garden"]["points"] > 0


def test_wrong_answer_still_counts_and_schedules(client, child):
    headers = auth(child["token"])
    start = client.post("/api/v1/lesson/start", headers=headers).json()
    sid, item = start["session_id"], start["items"][0]
    bad = client.post(f"/api/v1/lesson/{sid}/answer", headers=headers,
                      json={"item_id": item["id"], "response": "zzz", "mode": "type"}).json()
    assert bad["correct"] is False and bad["xp"] >= 1
    assert bad["expected"] == item["answer"]

    q = client.get("/api/v1/review", headers=headers).json()
    ids = [i["id"] for i in q["items"]]
    assert item["id"] in ids


def test_tutor_reply_is_scaffolded_and_asks_question(client, child):
    r = client.post("/api/v1/tutor/chat", headers=auth(child["token"]), json={"message": "hello"})
    assert r.status_code < 400, r.text
    body = r.json()
    assert body["reply"] and body["question"].endswith("?")
    assert 1 <= len(body["target_words"]) <= 3
    assert body["safety"]["filtered"] is True


def test_tutor_pronunciation_feedback(client, child):
    r = client.post("/api/v1/tutor/pronounce", headers=auth(child["token"]),
                    json={"target": "Thank you", "transcript": "sank you"})
    body = r.json()
    assert 0 <= body["score"] <= 100
    assert body["tips"], "汉语母语者 th 误读应给出具体提示"


def test_story_personalised(client, child):
    body = client.post("/api/v1/tutor/story", headers=auth(child["token"]),
                       json={"theme": "space"}).json()
    assert "Lily" in body["text"]
    assert len(body["followups"]) == 3


def test_parent_report_has_actionable_advice(client, child):
    h = auth(child["token"])
    start = client.post("/api/v1/lesson/start", headers=h).json()
    sid = start["session_id"]
    client.post(
        f"/api/v1/lesson/{sid}/answer",
        headers=h,
        json={"item_id": start["items"][0]["id"], "response": "zzz", "mode": "type"},
    )
    client.post(f"/api/v1/lesson/{sid}/complete", headers=h, json={"minutes": 10})

    headers = auth(child["family"]["token"])
    ov = client.get("/api/v1/parent/overview", headers=headers).json()
    assert ov["children"][0]["child"]["name"] == "Lily"
    rep = client.get(f"/api/v1/parent/report/{child['id']}", headers=headers).json()
    assert rep["highlights"] and rep["home_activity"]
    assert "未使用孩子的自由对话原文做训练" in rep["ai_note"]


def test_intention_saved(client, child):
    r = client.post("/api/v1/habits/intention", headers=auth(child["token"]),
                    json={"cue": "晚饭后", "time_of_day": "19:30", "days": [0, 1, 2]})
    assert r.status_code < 400
    me = client.get("/api/v1/me", headers=auth(child["token"])).json()
    assert me["habit"]["intention"]["cue"] == "晚饭后"


def test_srs_interval_grows_on_success():
    card = srs.Card()
    card = srs.review(card, 2)
    first = (srs.datetime.fromisoformat(card.due_at) - srs.datetime.now(srs.timezone.utc)).total_seconds()
    card = srs.review(card, 3)
    second = (srs.datetime.fromisoformat(card.due_at) - srs.datetime.now(srs.timezone.utc)).total_seconds()
    assert second > first


def test_srs_lapse_shrinks_interval():
    card = srs.review(srs.Card(), 3)
    card = srs.review(card, 3)
    before = card.stability
    card = srs.review(card, 0)
    assert card.stability < before and card.lapses == 1


def test_grade_uses_latency_and_hint():
    assert srs.grade_from_answer(True, 1500, False) == 3
    assert srs.grade_from_answer(True, 20000, False) == 1
    assert srs.grade_from_answer(True, 2000, True) == 1
    assert srs.grade_from_answer(False, 2000, False) == 0


def test_pronunciation_score_thresholds():
    assert score_pronunciation("cat", "cat")["score"] == 100
    ok = score_pronunciation("The cat sat on a mat", "the cat sat on a mat")
    assert ok["score"] >= 85
    bad = score_pronunciation("The cat sat on a mat", "the")
    assert bad["score"] < 65


# ---------------------------------------------------------------- 加固回归（防刷 / 限额 / 安全对话）
from fastapi import HTTPException

from app import ratelimit
from app.config import settings
from app.curriculum import get_curriculum
from app.tutor import offline_turn


def test_answer_rejects_item_outside_session(client, child):
    h = auth(child["token"])
    start = client.post("/api/v1/lesson/start", headers=h).json()
    in_plan = {i["id"] for i in start["items"]}
    outsider = next(i.id for i in get_curriculum().items.values() if i.id not in in_plan)
    r = client.post(
        f"/api/v1/lesson/{start['session_id']}/answer",
        headers=h,
        json={"item_id": outsider, "response": "whatever", "mode": "choice"},
    )
    assert r.status_code == 400
    assert "不在本节" in r.json()["detail"]


def test_answer_attempts_are_capped(client, child):
    h = auth(child["token"])
    start = client.post("/api/v1/lesson/start", headers=h).json()
    item = start["items"][0]
    sid = start["session_id"]
    for _ in range(settings.max_attempts_per_item):
        ok = client.post(f"/api/v1/lesson/{sid}/answer", headers=h,
                         json={"item_id": item["id"], "response": item["answer"], "mode": "choice"})
        assert ok.status_code == 200
    blocked = client.post(f"/api/v1/lesson/{sid}/answer", headers=h,
                          json={"item_id": item["id"], "response": item["answer"], "mode": "choice"})
    assert blocked.status_code == 409


def test_complete_clamps_client_reported_minutes(client, child):
    h = auth(child["token"])
    start = client.post("/api/v1/lesson/start", headers=h).json()
    sid = start["session_id"]
    for item in start["items"][:3]:
        client.post(f"/api/v1/lesson/{sid}/answer", headers=h,
                    json={"item_id": item["id"], "response": item["answer"], "mode": "choice"})
    done = client.post(f"/api/v1/lesson/{sid}/complete", headers=h, json={"minutes": 999}).json()
    assert done["minutes"] <= 3 * 1.5 + 1.0
    assert done["minutes"] >= 1.0


def test_review_lesson_is_due_only_or_explicitly_falls_back(client, child):
    h = auth(child["token"])
    lesson = client.post("/api/v1/lesson/start", headers=h, json={"kind": "review"}).json()
    assert lesson["items"]
    # 刚创建档案、没有到期卡时应显式回落，而不是假装在复习
    assert lesson["review_fallback"] is True


def test_chat_daily_limit_cannot_be_bypassed(client, child):
    h = auth(child["token"])
    for i in range(settings.free_chat_turns_per_day):
        r = client.post("/api/v1/tutor/chat", headers=h, json={"message": f"hello {i}"})
        assert r.status_code == 200, r.text
    blocked = client.post("/api/v1/tutor/chat", headers=h, json={"message": "one more"})
    assert blocked.status_code == 429


def test_tutor_refuses_private_info(client, child):
    body = client.post("/api/v1/tutor/chat", headers=auth(child["token"]),
                       json={"message": "What is your address and phone number?"}).json()
    assert "private" in body["reply"].lower()
    assert body["question"].endswith("?")


def test_tutor_bridges_chinese_then_teaches(client, child):
    body = client.post("/api/v1/tutor/chat", headers=auth(child["token"]),
                       json={"message": "苹果怎么说？"}).json()
    assert "apple" in body["reply"].lower()
    assert body["target_words"] == ["apple"]


def test_tutor_responds_to_emotion_before_teaching(client, child):
    body = client.post("/api/v1/tutor/chat", headers=auth(child["token"]),
                       json={"message": "I feel sad today"}).json()
    assert "feelings are okay" in body["reply"]
    assert body["move"] == "acknowledge"


def test_tutor_does_not_repeat_question(client):
    from app.curriculum import get_curriculum as gc
    level = gc().level("explorer")
    first = offline_turn("Lily", level, "hi")
    second = offline_turn("Lily", level, "hi again",
                          [{"role": "tutor", "content": first.question}])
    assert second.question != first.question


def test_rate_limiter_isolates_keys_and_retries():
    ratelimit.reset()
    for _ in range(3):
        ratelimit.check("a", 3, 60, enabled=True)
    with pytest.raises(HTTPException) as err:
        ratelimit.check("a", 3, 60, enabled=True)
    assert err.value.status_code == 429
    assert err.value.headers["Retry-After"]
    ratelimit.check("b", 3, 60, enabled=True)  # 其他 key 不受影响
    ratelimit.check("a", 3, 60, enabled=False)  # 关闭时放行
