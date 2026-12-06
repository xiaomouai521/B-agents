import pytest

from app import srs
from app.billing import PLANS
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


def test_story_has_readable_content(client, child):
    """故事必须有真内容：多段正文 + 生词 + 理解题，而不是一句模板。"""
    body = client.post("/api/v1/tutor/story", headers=auth(child["token"]),
                       json={"theme": "space"}).json()
    assert body["source"] in ("library", "llm")
    assert len(body["paragraphs"]) >= 2
    assert len(body["text"].split()) >= 30
    assert body["title"] and body["title_zh"]
    assert body["questions"] and "options" in body["questions"][0]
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
    # 固定时间基准 + 到期时复习：用真实时钟会因「提前复习不给增益」而偶发失败
    base = srs.datetime(2026, 1, 1, tzinfo=srs.timezone.utc)
    card = srs.review(srs.Card(), 2, now=base)
    first = (srs.datetime.fromisoformat(card.due_at) - base).total_seconds()

    at_due = srs.datetime.fromisoformat(card.due_at)
    card = srs.review(card, 3, now=at_due)
    second = (srs.datetime.fromisoformat(card.due_at) - at_due).total_seconds()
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
    """免费套餐 8 轮：第 9 轮必须是 402，并带上「升级能得到什么」。"""
    h = auth(child["token"])
    limit = PLANS["free"]["quota"]["chat"]
    for i in range(limit):
        r = client.post("/api/v1/tutor/chat", headers=h, json={"message": f"hello {i}"})
        assert r.status_code == 200, r.text
    blocked = client.post("/api/v1/tutor/chat", headers=h, json={"message": "one more"})
    assert blocked.status_code == 402
    body = blocked.json()["detail"]
    assert body["code"] == "quota_exceeded" and body["kind"] == "chat"
    assert body["upgrade"]["limit"] > limit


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


# ---------------------------------------------------------------- 复习三段式 + 幂等重放
from app.curriculum import build_review_steps
from app.db import q1, tx


def _make_due(child_id: str, item_ids: list[str]) -> None:
    with tx() as conn:
        for iid in item_ids:
            conn.execute(
                "INSERT INTO item_state(child_id,item_id,stability,difficulty,reps,lapses,due_at,last_grade,updated_at)"
                " VALUES (?,?,?,?,?,?,?,?,datetime('now'))"
                " ON CONFLICT(child_id,item_id) DO UPDATE SET due_at=excluded.due_at, reps=2",
                (child_id, iid, 1.0, 5.0, 2, 0, "2020-01-01T00:00:00+00:00", 2),
            )


def _reps(child_id: str, item_id: str) -> int:
    with tx() as conn:
        row = q1(conn, "SELECT reps FROM item_state WHERE child_id=? AND item_id=?", (child_id, item_id))
    return row["reps"] if row else 0


def test_review_steps_structure():
    from app.curriculum import get_curriculum
    level = get_curriculum().level("explorer")
    items = level.all_items()[:3]
    steps = build_review_steps(items, level)
    assert [s["stage"] for s in steps].count("recognize") == 3
    assert [s["stage"] for s in steps].count("recall") == 3
    assert [s["stage"] for s in steps].count("produce") == 2
    # 回忆与造句不能把答案塞进下发数据里
    assert all("answer" not in s for s in steps if s["stage"] == "recall")
    assert all(s["scaffold"] for s in steps if s["stage"] == "produce")
    assert steps[0]["step_id"].endswith(":recognize")


def test_review_session_exposes_three_stages(client, child):
    _make_due(child["id"], ["e-apple", "e-banana", "e-milk"])
    lesson = client.post("/api/v1/lesson/start", headers=auth(child["token"]),
                         json={"kind": "review"}).json()
    assert lesson["review_fallback"] is False
    stages = {s["stage"] for s in lesson["steps"]}
    assert stages == {"recognize", "recall", "produce"}
    assert [p["phase"] for p in lesson["plan"]] == ["recognize", "recall", "produce"]


def test_recognize_is_warmup_and_recall_advances_srs(client, child):
    _make_due(child["id"], ["e-apple"])
    h = auth(child["token"])
    lesson = client.post("/api/v1/lesson/start", headers=h, json={"kind": "review"}).json()
    rec = next(s for s in lesson["steps"] if s["stage"] == "recognize")
    before = _reps(child["id"], rec["item_id"])

    r1 = client.post(f"/api/v1/lesson/{lesson['session_id']}/answer", headers=h,
                     json={"item_id": rec["item_id"], "step_id": rec["step_id"],
                           "response": "apple", "mode": "choice"}).json()
    assert r1["correct"] is True and r1["stage"] == "recognize"
    assert _reps(child["id"], rec["item_id"]) == before, "重认只是热身，不应推进记忆排程"

    rc = next(s for s in lesson["steps"] if s["stage"] == "recall" and s["item_id"] == rec["item_id"])
    r2 = client.post(f"/api/v1/lesson/{lesson['session_id']}/answer", headers=h,
                     json={"item_id": rc["item_id"], "step_id": rc["step_id"],
                           "response": "apple", "mode": rc["mode"]}).json()
    assert r2["correct"] is True and r2["stage"] == "recall"
    assert _reps(child["id"], rec["item_id"]) > before, "回忆成功应推进记忆排程"


def test_produce_is_lenient_but_not_free(client, child):
    _make_due(child["id"], ["e-apple", "e-banana", "e-milk"])
    h = auth(child["token"])
    lesson = client.post("/api/v1/lesson/start", headers=h, json={"kind": "review"}).json()
    prod = next(s for s in lesson["steps"] if s["stage"] == "produce")

    good = client.post(f"/api/v1/lesson/{lesson['session_id']}/answer", headers=h,
                       json={"item_id": prod["item_id"], "step_id": prod["step_id"],
                             "response": "I like apples very much.", "mode": "speak"}).json()
    assert good["correct"] is True and good["production"] is True

    short = client.post(f"/api/v1/lesson/{lesson['session_id']}/answer", headers=h,
                        json={"item_id": prod["item_id"], "step_id": prod["step_id"],
                              "response": "apple", "mode": "speak"}).json()
    assert short["correct"] is False and short["needs_full_sentence"] is True
    assert short["example"], "造句失败时应给可模仿的例句"


def test_step_outside_session_rejected(client, child):
    _make_due(child["id"], ["e-apple"])
    h = auth(child["token"])
    lesson = client.post("/api/v1/lesson/start", headers=h, json={"kind": "review"}).json()
    r = client.post(f"/api/v1/lesson/{lesson['session_id']}/answer", headers=h,
                    json={"item_id": "e-apple", "step_id": "e-apple:produce-typo",
                          "response": "x", "mode": "speak"})
    assert r.status_code == 400


def test_idempotent_replay_does_not_double_count(client, child):
    _make_due(child["id"], ["e-apple"])
    h = auth(child["token"])
    lesson = client.post("/api/v1/lesson/start", headers=h, json={"kind": "review"}).json()
    rec = next(s for s in lesson["steps"] if s["stage"] == "recognize")
    payload = {"item_id": rec["item_id"], "step_id": rec["step_id"], "response": "apple",
               "mode": "choice", "client_event_id": "offline-abc-123"}

    first = client.post(f"/api/v1/lesson/{lesson['session_id']}/answer", headers=h, json=payload).json()
    me_before = client.get("/api/v1/me", headers=h).json()["progress"]["xp"]
    second = client.post(f"/api/v1/lesson/{lesson['session_id']}/answer", headers=h, json=payload).json()
    me_after = client.get("/api/v1/me", headers=h).json()["progress"]["xp"]

    assert first["replayed"] is False and second["replayed"] is True
    assert second["xp"] == 0
    assert me_after == me_before, "重放不能重复加 XP"
    assert second["expected"] == "apple"


# ---------------------------------------------------------------- 音素级发音评测
import asyncio
import base64

from app import pronunciation


def _azure_payload():
    return {
        "RecognitionStatus": "Success",
        "NBest": [{
            "Display": "thank you",
            "PronunciationAssessment": {
                "AccuracyScore": 78.4, "FluencyScore": 81.2,
                "CompletenessScore": 100, "PronScore": 79.6,
            },
            "Words": [
                {"Word": "thank", "PronunciationAssessment": {"AccuracyScore": 61.0, "ErrorType": "Mispronunciation"},
                 "Phonemes": [
                     {"Phoneme": "TH", "PronunciationAssessment": {"AccuracyScore": 32.0}},
                     {"Phoneme": "AE", "PronunciationAssessment": {"AccuracyScore": 74.0}},
                     {"Phoneme": "NG", "PronunciationAssessment": {"AccuracyScore": 91.0}},
                     {"Phoneme": "K", "PronunciationAssessment": {"AccuracyScore": 88.0}},
                 ]},
                {"Word": "you", "PronunciationAssessment": {"AccuracyScore": 97.0, "ErrorType": "None"},
                 "Phonemes": [{"Phoneme": "IY", "PronunciationAssessment": {"AccuracyScore": 96.0}}]},
            ],
        }],
    }


def test_parse_azure_maps_phonemes_and_tips():
    out = pronunciation.parse_azure(_azure_payload(), "Thank you")
    assert out["provider"] == "azure"
    assert out["score"] == 80
    assert out["accuracy"] == 78.4 and out["completeness"] == 100
    assert out["phonemes"][0]["phoneme"] == "TH" and out["phonemes"][0]["score"] == 32
    assert any("舌尖" in tip for tip in out["tips"]), "TH 低分应给出舌位提示"


def test_score_audio_uses_injected_transport():
    async def fake_post(url, headers, audio):
        assert "Pronunciation-Assessment" in headers
        assert headers["Ocp-Apim-Subscription-Key"] == "k"
        return _azure_payload()

    from types import SimpleNamespace
    original = pronunciation.settings
    pronunciation.settings = SimpleNamespace(
        azure_speech_key="k", azure_speech_region="eastasia",
        pronounce_timeout=5, max_pronounce_bytes=2_000_000,
    )
    try:
        out = asyncio.run(pronunciation.score_audio("Thank you", b"RIFF....", "audio/wav", post=fake_post))
        assert out["provider"] == "azure" and out["score"] == 80
    finally:
        pronunciation.settings = original


def test_score_audio_falls_back_for_unsupported_mime():
    out = asyncio.run(pronunciation.score_audio("Thank you", b"\x1aE\xdf\xa3", "audio/webm", "sank you"))
    assert out["provider"] == "text"
    assert out["score"] < 85
    assert "note" in out and "不支持" in out["note"]


def test_pronounce_status_reports_fallback(client):
    body = client.get("/api/v1/tutor/pronounce/status").json()
    assert body["provider"] in ("text", "azure")
    assert body["fallback"] == "text"
    assert body["provider"] == "text", "测试环境未配置 Azure，应报告文本模式"


def test_pronounce_audio_requires_configuration(client, child):
    r = client.post("/api/v1/tutor/pronounce-audio", headers=auth(child["token"]),
                    json={"target": "Thank you",
                          "audio_base64": base64.b64encode(b"RIFF\x00\x00\x00\x00WAVEfmt ").decode(),
                          "mime": "audio/wav"})
    assert r.status_code == 503
    assert "未配置" in r.json()["detail"]


def test_pronounce_audio_endpoint_with_configured_provider(client, child, monkeypatch):
    monkeypatch.setattr(pronunciation, "azure_enabled", lambda: True)

    async def fake_score(target, audio, mime, transcript=""):
        return pronunciation.parse_azure(_azure_payload(), target)

    monkeypatch.setattr(pronunciation, "score_audio", fake_score)
    r = client.post("/api/v1/tutor/pronounce-audio", headers=auth(child["token"]),
                    json={"target": "Thank you",
                          "audio_base64": base64.b64encode(b"RIFF\x00\x00\x00\x00WAVEfmt ").decode(),
                          "mime": "audio/wav"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["provider"] == "azure" and body["phonemes"]


# ---------------------------------------------------------------- 本轮：step_id 兜底 / 旧库迁移 / A2 扩容
def test_answer_accepts_step_id_without_item_id(client, child):
    """H5 只回传 step_id 也要能作答：item_id 由 "<item>:<stage>" 反推。"""
    _make_due(child["id"], ["e-apple"])
    h = auth(child["token"])
    lesson = client.post("/api/v1/lesson/start", headers=h, json={"kind": "review"}).json()
    rec = next(s for s in lesson["steps"] if s["stage"] == "recognize")
    r = client.post(
        f"/api/v1/lesson/{lesson['session_id']}/answer",
        headers=h,
        json={"step_id": rec["step_id"], "response": "apple", "mode": "choice"},
    )
    assert r.status_code == 200, r.text
    assert r.json()["correct"] is True and r.json()["stage"] == "recognize"


def test_answer_needs_item_id_or_step_id(client, child):
    h = auth(child["token"])
    lesson = client.post("/api/v1/lesson/start", headers=h, json={"kind": "lesson"}).json()
    r = client.post(
        f"/api/v1/lesson/{lesson['session_id']}/answer",
        headers=h,
        json={"response": "apple", "mode": "choice"},
    )
    assert r.status_code == 400


def test_legacy_db_gets_new_columns_and_idempotent_index():
    """旧版本地库没有 step_id / client_event_id，迁移后必须能建唯一索引。"""
    import sqlite3

    from app.db import _ensure_columns

    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute(
        "CREATE TABLE practice_events (id TEXT PRIMARY KEY, child_id TEXT NOT NULL,"
        " session_id TEXT NOT NULL, item_id TEXT NOT NULL, skill TEXT NOT NULL,"
        " correct INTEGER NOT NULL, grade INTEGER NOT NULL, latency_ms INTEGER,"
        " hint_used INTEGER NOT NULL DEFAULT 0, is_review INTEGER NOT NULL DEFAULT 0,"
        " created_at TEXT NOT NULL)"
    )
    _ensure_columns(conn, "practice_events", {"step_id": "TEXT", "client_event_id": "TEXT"})
    cols = {row["name"] for row in conn.execute("PRAGMA table_info(practice_events)")}
    assert {"step_id", "client_event_id"} <= cols
    conn.execute(
        "CREATE UNIQUE INDEX idx_events_idempotent ON practice_events(session_id, client_event_id)"
        " WHERE client_event_id IS NOT NULL"
    )


def test_pathfinder_covers_a2_expression_and_digital_citizenship():
    from app.curriculum import get_curriculum

    level = get_curriculum().level("pathfinder")
    unit_ids = {u.id for u in level.units}
    assert {"u13-science", "u14-opinion", "u15-digital"} <= unit_ids
    assert len(level.units) >= 7
    items = level.all_items()
    assert len(items) >= 80
    # 同一级别内不出现重复文本，避免选项互相撞车
    texts = [i.text for i in items]
    assert len(texts) == len(set(texts))
    assert all(u.can_do for u in level.units)


def test_srs_tolerates_naive_due_at():
    """手工导入/旧库的 due_at 可能没有时区，复习不能因此 500。"""
    from app.srs import Card, review

    card = Card(stability=2.0, difficulty=5.0, reps=2, lapses=0, due_at="2026-01-01T00:00:00")
    updated = review(card, 3)
    assert updated.due_at and updated.stability >= card.stability


def test_h5_hidden_overlay_cannot_swallow_all_clicks():
    """回归：.sheet-layer 自带 display:grid 会覆盖 [hidden]，变成透明全屏遮罩。

    jsdom 里点击是程序触发的、不经过命中测试，所以只能靠这条静态断言守住。
    """
    import pathlib

    h5 = pathlib.Path(__file__).resolve().parents[2] / "h5"
    css = (h5 / "styles.css").read_text(encoding="utf-8")
    js = (h5 / "app.js").read_text(encoding="utf-8")

    assert "[hidden] { display: none !important; }" in css
    assert "guardOverlay" in js          # 旧缓存 CSS 下的兜底自检
    assert "showSheet(layer)" in js      # 弹层显隐统一走 helper
    assert "hideSheet(layer)" in js


def test_token_accepted_from_custom_header_and_query(client, child):
    """预览代理可能剥掉 Authorization：自定义头与 URL 参数都必须能鉴权。"""
    r = client.get("/api/v1/me", headers={"X-StarSprout-Token": child["token"]})
    assert r.status_code == 200, r.text

    r = client.get(f"/api/v1/me?t={child['token']}")
    assert r.status_code == 200, r.text

    fresh = client.post("/api/v1/auth/family", json={"pin": "4321"}).json()
    r = client.post(
        "/api/v1/children",
        json={"name": "Dad", "age": 7, "daily_goal": 12, "consent": True},
        headers={"X-StarSprout-Token": fresh["token"]},
    )
    assert r.status_code == 200, r.text


def test_echo_endpoint_reports_headers(client):
    r = client.get("/api/v1/health/echo", headers={"X-StarSprout-Token": "abc"})
    body = r.json()
    assert r.status_code == 200
    assert body["has_custom_token"] is True
    assert "x-starsprout-token" in body["headers"]


# ---------------------------------------------------------------- 本轮：读物 / 合规 / 可观测性
def test_creating_child_requires_guardian_consent(client, family):
    r = client.post(
        "/api/v1/children",
        json={"name": "NoConsent", "age": 7, "daily_goal": 12},
        headers={"Authorization": f"Bearer {family['token']}"},
    )
    assert r.status_code == 400
    assert "监护人" in r.json()["detail"]


def test_reader_list_matches_child_level(client, child):
    h = auth(child["token"])
    data = client.get("/api/v1/reader", headers=h).json()
    assert data["level"] == "explorer"
    assert data["readers"], "explorer 级别应该有读物"
    assert all(r["word_count"] >= 40 for r in data["readers"])


def test_reader_public_payload_never_leaks_answer(client, child):
    h = auth(child["token"])
    first = client.get("/api/v1/reader", headers=h).json()["readers"][0]
    detail = client.get(f"/api/v1/reader/{first['unit_id']}", headers=h).json()
    assert detail["text"] and detail["question"]["options"]
    assert "answer_index" not in detail["question"]
    assert "explain_zh" not in detail["question"]
    assert "answer" not in detail


def test_reader_answer_is_correct_and_idempotent_per_day(client, child):
    from app.curriculum import get_curriculum

    h = auth(child["token"])
    first = client.get("/api/v1/reader", headers=h).json()["readers"][0]
    reader = get_curriculum().reader(first["unit_id"])
    correct_option = reader.question.options[reader.question.answer_index]

    r1 = client.post(f"/api/v1/reader/{first['unit_id']}/answer", headers=h,
                     json={"response": correct_option})
    assert r1.status_code == 200, r1.text
    body = r1.json()
    assert body["correct"] is True and body["xp"] > 0 and body["already_done"] is False

    r2 = client.post(f"/api/v1/reader/{first['unit_id']}/answer", headers=h,
                     json={"response": correct_option})
    assert r2.json()["already_done"] is True and r2.json()["xp"] == 0


def test_reader_rejects_other_level_unit(client, child):
    h = auth(child["token"])   # explorer 6 岁
    r = client.get("/api/v1/reader/u15-digital", headers=h)
    assert r.status_code == 404


def test_privacy_policy_is_structured():
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as c:
        body = c.get("/api/v1/privacy").json()
    assert body["guardian_rights"] and body["never_collect"]
    assert "录音" in body["retention"] or "删除" in body["retention"]


def test_parent_can_export_then_delete_child(client, child):
    fam = child["family"]
    h = {"Authorization": f"Bearer {fam['token']}"}
    export = client.get(f"/api/v1/parent/export/{child['id']}", headers=h).json()
    assert export["child"]["id"] == child["id"]
    assert "practice_events" in export and "speech_samples" in export

    deleted = client.delete(f"/api/v1/parent/children/{child['id']}", headers=h).json()
    assert deleted["deleted"] is True
    assert client.get("/api/v1/me", headers=auth(child["token"])).status_code in (401, 404, 403)


def test_metrics_counts_api_requests(client):
    client.get("/api/v1/health")
    body = client.get("/api/v1/metrics").json()
    assert body["requests"] > 0
    assert "by_status" in body and "slowest" in body
    assert body["errors_5xx"] >= 0


def test_parent_report_includes_speaking_trend(client, child):
    from app import services

    services.record_speech(
        child["id"],
        "apple",
        {"score": 62, "phonemes": [{"phoneme": "æ", "score": 45}, {"phoneme": "p", "score": 90}]},
    )
    h = {"Authorization": f"Bearer {child['family']['token']}"}
    report = client.get(f"/api/v1/parent/report/{child['id']}", headers=h).json()
    speaking = report["speaking"]
    assert speaking["samples"] >= 1
    assert speaking["avg_score"] == 62
    assert speaking["weak_phonemes"][0]["phoneme"] == "æ"


# ---------------------------------------------------------------- 本轮：订阅 / 配额
def test_billing_catalog_is_public_and_priced(client):
    r = client.get("/api/v1/billing/plans")
    assert r.status_code == 200
    body = r.json()
    plans = {p["id"]: p for p in body["plans"]}
    assert set(plans) == {"free", "plus", "family"}
    assert plans["plus"]["price"]["year"] == 19900      # ¥199
    assert plans["family"]["price"]["year"] == 39900    # ¥399
    assert plans["plus"]["recommended"] is True
    assert body["sandbox"] is True


def test_free_family_state_shows_quota(client, family):
    body = client.get("/api/v1/billing/me", headers=auth(family["token"])).json()
    assert body["plan"] == "free"
    quotas = {q["kind"]: q for q in body["quotas"]}
    assert quotas["chat"]["limit"] == PLANS["free"]["quota"]["chat"]
    assert quotas["children"]["limit"] == 1
    assert quotas["chat"]["left"] == quotas["chat"]["limit"]
    assert body["receipts"] == []


def test_checkout_upgrades_plan_and_limits(client, family):
    h = auth(family["token"])
    r = client.post("/api/v1/billing/checkout", headers=h, json={"plan": "plus", "cycle": "year"})
    assert r.status_code == 200, r.text
    receipt = r.json()
    assert receipt["sandbox"] is True
    assert receipt["amount_cents"] == 19900
    ent = receipt["entitlement"]
    assert ent["plan"] == "plus"
    assert {q["kind"]: q for q in ent["quotas"]}["chat"]["limit"] == PLANS["plus"]["quota"]["chat"]

    after = client.get("/api/v1/billing/me", headers=h).json()
    assert after["plan"] == "plus"
    assert len(after["receipts"]) == 1
    assert after["days_left"] >= 360


def test_checkout_rejects_unknown_plan(client, family):
    r = client.post("/api/v1/billing/checkout", headers=auth(family["token"]),
                    json={"plan": "pro", "cycle": "year"})
    assert r.status_code in (400, 422)


def test_free_plan_blocks_extra_child_with_upgrade_hint(client, family):
    h = auth(family["token"])
    first = client.post("/api/v1/children", headers=h,
                        json={"name": "One", "age": 6, "daily_goal": 10, "consent": True})
    assert first.status_code == 200, first.text
    second = client.post("/api/v1/children", headers=h,
                         json={"name": "Two", "age": 8, "daily_goal": 10, "consent": True})
    assert second.status_code == 402
    detail = second.json()["detail"]
    assert detail["kind"] == "children" and detail["upgrade"]["plan"] == "plus"

    client.post("/api/v1/billing/checkout", headers=h, json={"plan": "plus", "cycle": "month"})
    third = client.post("/api/v1/children", headers=h,
                        json={"name": "Two", "age": 8, "daily_goal": 10, "consent": True})
    assert third.status_code == 200, third.text


def test_story_quota_unlocks_after_upgrade(client, child):
    h = auth(child["token"])
    limit = PLANS["free"]["quota"]["story"]
    for _ in range(limit):
        assert client.post("/api/v1/tutor/story", headers=h, json={"theme": "space"}).status_code == 200
    blocked = client.post("/api/v1/tutor/story", headers=h, json={"theme": "space"})
    assert blocked.status_code == 402
    assert blocked.json()["detail"]["kind"] == "story"

    client.post("/api/v1/billing/checkout", headers=auth(child["family"]["token"]),
                json={"plan": "family", "cycle": "year"})
    assert client.post("/api/v1/tutor/story", headers=h, json={"theme": "space"}).status_code == 200


def test_cancel_returns_to_free(client, family):
    h = auth(family["token"])
    client.post("/api/v1/billing/checkout", headers=h, json={"plan": "family", "cycle": "year"})
    body = client.post("/api/v1/billing/cancel", headers=h).json()
    assert body["plan"] == "free"
    assert body["expires_at"] is None


def test_expired_plan_falls_back_to_free(client, family):
    h = auth(family["token"])
    client.post("/api/v1/billing/checkout", headers=h, json={"plan": "plus", "cycle": "month"})
    with tx() as conn:
        conn.execute(
            "UPDATE families SET plan_expires_at=? WHERE id=?",
            ("2020-01-01T00:00:00+00:00", family["family_id"]),
        )
    body = client.get("/api/v1/billing/me", headers=h).json()
    assert body["plan"] == "free"
    assert body["days_left"] == 0


def test_me_exposes_remaining_chat_quota(client, child):
    body = client.get("/api/v1/me", headers=auth(child["token"])).json()
    assert body["plan"] == "free"
    assert body["quota"]["chat"]["limit"] == PLANS["free"]["quota"]["chat"]
    assert body["quota"]["chat"]["left"] == PLANS["free"]["quota"]["chat"]


def test_parent_can_advance_child_level(client, child):
    """孩子过生日后要能升到下一级，且不清空已有进度。"""
    h = auth(child["family"]["token"])
    before = client.get("/api/v1/me", headers=auth(child["token"])).json()
    r = client.post(f"/api/v1/parent/children/{child['id']}/age", headers=h, json={"age": 9})
    assert r.status_code == 200, r.text
    assert r.json()["child"]["level_id"] == "pathfinder"

    after = client.get("/api/v1/me", headers=auth(child["token"])).json()
    assert after["child"]["level"]["id"] == "pathfinder"
    assert after["progress"]["xp"] >= before["progress"]["xp"]

    bad = client.post(f"/api/v1/parent/children/{child['id']}/age", headers=h, json={"age": 15})
    assert bad.status_code == 422


def test_child_token_cannot_change_own_level(client, child):
    r = client.post(
        f"/api/v1/parent/children/{child['id']}/age",
        headers=auth(child["token"]),
        json={"age": 12},
    )
    assert r.status_code == 403


# ---------------------------------------------------------------- 本轮：故事库 / 运营后台 / 兑换码
def test_story_shelf_lists_level_stories(client, child):
    h = auth(child["token"])
    data = client.get("/api/v1/stories", headers=h).json()
    assert data["level"] == "explorer"
    assert len(data["stories"]) == 4
    assert {s["theme"] for s in data["stories"]} == {"adventure", "animals", "space", "bedtime"}
    assert data["themes"][0]["label"]


def test_story_detail_hides_answers_and_has_content(client, child):
    h = auth(child["token"])
    st = client.get("/api/v1/stories/st-map", headers=h).json()
    assert len(st["paragraphs"]) >= 3
    assert st["word_count"] > 60
    assert st["glossary"] and st["glossary"][0]["zh"]
    assert st["questions"] and "answer_index" not in st["questions"][0]
    assert st["questions"][0]["options"]


def test_story_answer_awards_xp_once_per_day(client, child):
    h = auth(child["token"])
    st = client.get("/api/v1/stories/st-map", headers=h).json()
    wrong = [o for o in st["questions"][0]["options"]]
    correct = "In the attic"                     # st-map 第一题答案
    assert correct in wrong
    first = client.post("/api/v1/stories/st-map/answer", headers=h, json={"response": correct})
    assert first.status_code == 200, first.text
    body = first.json()
    assert body["correct"] is True and body["xp"] == 8
    again = client.post("/api/v1/stories/st-map/answer", headers=h, json={"response": correct}).json()
    assert again["already_done"] is True and again["xp"] == 0


def test_story_from_other_level_is_404(client, child):
    h = auth(child["token"])
    r = client.get("/api/v1/stories/st-ball", headers=h)   # sprout 的故事
    assert r.status_code == 404


def test_ai_story_falls_back_to_library_without_key(client, child):
    h = auth(child["token"])
    body = client.post("/api/v1/tutor/story", headers=h, json={"theme": "space"}).json()
    assert body["source"] == "library"
    assert body["paragraphs"] and len(body["paragraphs"][0]) > 20
    assert body["title"] and body["talk"]


# ---------------------------------------------------------------- 运营后台
def admin_token(client) -> dict:
    r = client.post("/api/v1/admin/login", json={"password": "starsprout-admin"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_admin_requires_password_and_token(client):
    assert client.post("/api/v1/admin/login", json={"password": "nope"}).status_code == 401
    assert client.get("/api/v1/admin/overview").status_code in (401, 403)
    # 家长令牌不能进后台
    fam = client.post("/api/v1/auth/family", json={"pin": "1111"}).json()
    assert client.get("/api/v1/admin/overview", headers=fam and {"Authorization": f"Bearer {fam['token']}"}).status_code == 403


def test_admin_overview_has_operational_numbers(client, child):
    h = admin_token(client)
    body = client.get("/api/v1/admin/overview", headers=h).json()
    for key in ("families", "children", "active_today", "answers_total", "revenue_cents", "engine", "plans"):
        assert key in body
    assert body["families"] >= 1
    series = client.get("/api/v1/admin/stats?days=7", headers=h).json()["days"]
    assert len(series) == 7 and "answers" in series[0]


def test_admin_can_manual_grant_and_delete_family(client):
    h = admin_token(client)
    fam = client.post("/api/v1/auth/family", json={"pin": "2222"}).json()
    kid = client.post("/api/v1/children", headers=auth(fam["token"]),
                      json={"name": "Zed", "age": 7, "daily_goal": 10, "consent": True}).json()["child"]
    listing = client.get("/api/v1/admin/families?q=" + kid["name"], headers=h).json()
    assert listing["total"] >= 1
    fam_id = listing["families"][0]["id"]

    detail = client.get(f"/api/v1/admin/families/{fam_id}", headers=h).json()
    assert detail["children"][0]["name"] == "Zed"

    granted = client.post(f"/api/v1/admin/families/{fam_id}/plan", headers=h,
                          json={"plan": "plus", "days": 30})
    assert granted.status_code == 200
    assert granted.json()["plan"] == "plus"
    quotas = {q["kind"]: q for q in granted.json()["quotas"]}
    assert quotas["chat"]["limit"] == PLANS["plus"]["quota"]["chat"]

    assert client.delete(f"/api/v1/admin/families/{fam_id}", headers=h).json()["deleted"] is True
    assert client.get(f"/api/v1/admin/families/{fam_id}", headers=h).status_code == 404


def test_admin_generates_codes_and_parent_redeems(client):
    h = admin_token(client)
    fam = client.post("/api/v1/auth/family", json={"pin": "3333"}).json()
    client.post("/api/v1/children", headers=auth(fam["token"]),
                json={"name": "Yan", "age": 8, "daily_goal": 10, "consent": True})

    made = client.post("/api/v1/admin/redeem-codes", headers=h,
                       json={"plan": "family", "days": 90, "count": 2, "note": "test"}).json()
    assert len(made["codes"]) == 2 and made["codes"][0].startswith("SS-")

    listing = client.get("/api/v1/admin/redeem-codes", headers=h).json()
    assert listing["total"] >= 2

    code = made["codes"][0]
    redeemed = client.post("/api/v1/redeem", headers=auth(fam["token"]), json={"code": code})
    assert redeemed.status_code == 200, redeemed.text
    body = redeemed.json()
    assert body["plan"] == "family" and body["days"] == 90
    assert client.get("/api/v1/billing/me", headers=auth(fam["token"])).json()["plan"] == "family"

    again = client.post("/api/v1/redeem", headers=auth(fam["token"]), json={"code": code})
    assert again.status_code == 409
    bad = client.post("/api/v1/redeem", headers=auth(fam["token"]), json={"code": "SS-NOPE-NOPE"})
    assert bad.status_code == 404

    orders = client.get("/api/v1/admin/orders", headers=h).json()
    assert any(o["provider"] == "redeem" for o in orders["orders"])


def test_admin_config_roundtrip_and_offline_test(client):
    h = admin_token(client)
    cfg = client.get("/api/v1/admin/config", headers=h).json()
    assert cfg["llm"]["effective_engine"] == "offline"
    assert any(f["key"] == "llm_model" for f in cfg["fields"])

    saved = client.put("/api/v1/admin/config", headers=h,
                       json={"values": {"llm_model": "deepseek-chat", "story_max_words": "160"}})
    assert saved.status_code == 200, saved.text
    assert saved.json()["values"]["llm_model"] == "deepseek-chat"

    test = client.post("/api/v1/admin/config/test", headers=h).json()
    assert test["ok"] is False and test["engine"] == "offline"

    # 不可写的键会被忽略，不报 500
    ignored = client.put("/api/v1/admin/config", headers=h, json={"values": {"api_key": "sk-x"}})
    assert ignored.status_code == 400
