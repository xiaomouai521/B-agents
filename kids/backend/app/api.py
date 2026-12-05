"""HTTP API（/api/v1）。路由只负责鉴权、校验与序列化。"""
from __future__ import annotations

import base64
import binascii
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from . import billing
from . import pronunciation
from . import ratelimit
from . import services as svc
from .config import settings
from .curriculum import get_curriculum
from .security import current_principal, issue_token

router = APIRouter()
cur = get_curriculum()

Principal = Depends(current_principal)


def _parent(p: dict = Principal) -> dict:
    if p.get("role") != "parent":
        raise HTTPException(status_code=403, detail="需要家长权限")
    return p


def _child(p: dict = Principal) -> str:
    if p.get("role") != "child" or not p.get("child_id"):
        raise HTTPException(status_code=403, detail="请先选择孩子档案")
    return str(p["child_id"])


def _ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _limit(key: str, limit: int, window: int) -> None:
    ratelimit.check(key, limit, window, settings.rate_limit_enabled)


def _own_child(family_id: str, child_id: str) -> dict:
    child = svc.get_child(child_id)
    if child["family_id"] != family_id:
        raise HTTPException(status_code=403, detail="无权访问该档案")
    return child


# ------------------------------------------------------------------ 模型
class FamilyIn(BaseModel):
    pin: str = Field(min_length=4, max_length=8)


class LoginIn(BaseModel):
    code: str
    pin: str


class ChildIn(BaseModel):
    name: str = Field(min_length=1, max_length=24)
    age: int = Field(ge=3, le=12)
    daily_goal: int = Field(default=10, ge=5, le=30)
    avatar: str = "sprout"
    consent: bool = False        # 监护人同意；false 时拒绝建档（儿童隐私合规）


class AnswerIn(BaseModel):
    item_id: str | None = None    # 给了 step_id 时可省略，服务端从 "<item>:<stage>" 反推
    response: str = ""
    mode: str = "choice"          # choice | type | speak | listen
    latency_ms: int | None = None
    hint_used: bool = False
    step_id: str | None = None            # 复习三段式的步骤（重认/回忆/造句）
    client_event_id: str | None = None    # 离线补传的幂等键


class CompleteIn(BaseModel):
    minutes: float | None = None


class StartIn(BaseModel):
    kind: str = "lesson"          # lesson | review


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=600)


class StoryIn(BaseModel):
    theme: str = "adventure"


class PronounceIn(BaseModel):
    target: str
    transcript: str


class PronounceAudioIn(BaseModel):
    target: str = Field(min_length=1, max_length=200)
    audio_base64: str = Field(min_length=8, max_length=2_800_000)
    mime: str = "audio/wav"
    transcript: str = ""


class IntentionIn(BaseModel):
    cue: str = Field(min_length=2, max_length=80)
    time_of_day: str = "19:30"
    days: list[int] = [0, 1, 2, 3, 4, 5, 6]


class GoalIn(BaseModel):
    minutes: int = Field(ge=5, le=30)


# ------------------------------------------------------------------ 健康 / 内容
@router.get("/content")
def content(age: int | None = None) -> dict:
    level = cur.level_for_age(age) if age else cur.levels[0]
    return {
        "levels": [
            {"id": lv.id, "name": lv.name, "cefr": lv.cefr,
             "age_range": [lv.age_min, lv.age_max], "units": len(lv.units)}
            for lv in cur.levels
        ],
        "current": cur.overview(level.id),
        "philosophy": {
            "framework": "CEFR Pre-A1 → A2 + 自然拼读（Synthetic Phonics）+ 任务型教学（TBLT）",
            "principles": [
                "先听后说，声音先于字母",
                "每日 1 分钟也算数，习惯优先于进度",
                "用英语做事，而不是用英语考试",
                "错误是数据，不是评价",
            ],
        },
    }


# ------------------------------------------------------------------ 账号
@router.post("/auth/family")
def create_family(body: FamilyIn, request: Request) -> dict:
    # 60/h：共享出口（学校/小区 NAT）里 20 次太容易误伤真实用户
    _limit(f"family:new:{_ip(request)}", 60, 3600)
    fam = svc.create_family(body.pin)
    return {**fam, "token": issue_token({"role": "parent", "family_id": fam["family_id"]})}


@router.post("/auth/login")
def login(body: LoginIn, request: Request) -> dict:
    _limit(f"login:{_ip(request)}", 10, 600)
    fam = svc.login_family(body.code, body.pin)
    return {**fam, "token": issue_token({"role": "parent", "family_id": fam["family_id"]})}


@router.get("/children")
def children(p: dict = Depends(_parent)) -> dict:
    return {"children": svc.list_children(p["family_id"])}


@router.post("/children")
def add_child(body: ChildIn, p: dict = Depends(_parent)) -> dict:
    _limit(f"child:new:{p['family_id']}", 10, 3600)
    child = svc.create_child(
        p["family_id"], body.name, body.age, body.daily_goal, body.avatar, body.consent
    )
    return {"child": child}


@router.post("/children/{child_id}/select")
def select_child(child_id: str, p: dict = Depends(_parent)) -> dict:
    child = _own_child(p["family_id"], child_id)
    return {
        "child": child,
        "token": issue_token({"role": "child", "child_id": child["id"], "family_id": p["family_id"]}),
    }


# ------------------------------------------------------------------ 孩子主页
@router.get("/me")
def me(child_id: str = Depends(_child)) -> dict:
    state = svc.me_state(child_id)
    # 前端要显示「今天还能聊 3 轮」：把套餐与两项日配额一并带上，避免多一次请求
    st = billing.state(svc.get_child(child_id)["family_id"])
    state["plan"] = st["plan"]
    state["quota"] = {q["kind"]: q for q in st["quotas"] if q["kind"] in ("chat", "story")}
    return state


@router.get("/lesson/next")
def lesson_next(child_id: str = Depends(_child)) -> dict:
    return svc.build_lesson(child_id)


@router.post("/lesson/start")
def lesson_start(body: StartIn | None = None, child_id: str = Depends(_child)) -> dict:
    """兼容两种调用：JSON body（H5/客户端）与无 body（脚本/快速试接口）。

    历史实现把 kind 当成 query 参数，导致客户端传 body 时被静默忽略，
    「复习」实际一直在上普通课——这里同时收紧取值，避免任意字符串落库。
    """
    kind = (body.kind if body else "lesson")
    if kind not in ("lesson", "review"):
        kind = "lesson"
    return svc.start_session(child_id, kind)


@router.post("/lesson/{session_id}/answer")
def lesson_answer(session_id: str, body: AnswerIn, child_id: str = Depends(_child)) -> dict:
    _limit(f"answer:{child_id}", 150, 60)
    item_id = body.item_id
    if not item_id:
        if not body.step_id:
            raise HTTPException(status_code=400, detail="需要 item_id 或 step_id")
        # step_id 形如 "p-invention:recognize"，道具 id 本身不含冒号
        item_id = body.step_id.rsplit(":", 1)[0]
    return svc.answer(
        child_id, session_id, item_id, body.response, body.mode, body.latency_ms,
        body.hint_used, body.step_id, body.client_event_id,
    )


@router.post("/lesson/{session_id}/complete")
def lesson_complete(session_id: str, body: CompleteIn, child_id: str = Depends(_child)) -> dict:
    return svc.complete_session(child_id, session_id, body.minutes)


@router.get("/review")
def review(child_id: str = Depends(_child)) -> dict:
    return svc.review_queue(child_id)


# ------------------------------------------------------------------ AI 导师
@router.post("/tutor/chat")
async def tutor_chat(body: ChatIn, child_id: str = Depends(_child)) -> dict:
    _limit(f"chat:{child_id}", 40, 3600)
    return await svc.chat_async(child_id, body.message)


@router.post("/tutor/story")
async def tutor_story(body: StoryIn, child_id: str = Depends(_child)) -> dict:
    _limit(f"story:{child_id}", 20, 3600)
    return await svc.story(child_id, body.theme)


# ------------------------------------------------------------------ 故事书架
@router.get("/stories")
def stories(child_id: str = Depends(_child)) -> dict:
    return svc.story_list(child_id)


@router.get("/stories/{story_id}")
def story_detail(story_id: str, child_id: str = Depends(_child)) -> dict:
    _limit(f"storyread:{child_id}", 240, 3600)
    return svc.story_get(child_id, story_id)


class StoryAnswerIn(BaseModel):
    response: str = ""


@router.post("/stories/{story_id}/answer")
def story_answer(story_id: str, body: StoryAnswerIn, child_id: str = Depends(_child)) -> dict:
    _limit(f"storyread:{child_id}", 240, 3600)
    return svc.story_answer(child_id, story_id, body.response)


@router.get("/tutor/daily-card")
def tutor_daily(child_id: str = Depends(_child)) -> dict:
    return svc.daily_card(child_id)


@router.post("/tutor/pronounce")
def tutor_pronounce(body: PronounceIn, child_id: str = Depends(_child)) -> dict:
    return pronunciation.score_text(body.target, body.transcript)


@router.get("/tutor/pronounce/status")
def pronounce_status() -> dict:
    """客户端据此决定「录音频送音素级评测」还是「直接用文本评测」。"""
    return {
        "provider": pronunciation.provider(),
        "phoneme_level": pronunciation.azure_enabled(),
        "accepted_mime": sorted(pronunciation.AZURE_MIME),
        "fallback": "text",
    }


@router.post("/tutor/pronounce-audio")
async def tutor_pronounce_audio(body: PronounceAudioIn, child_id: str = Depends(_child)) -> dict:
    _limit(f"pronounce:{child_id}", 120, 3600)
    if not pronunciation.azure_enabled():
        raise HTTPException(
            status_code=503,
            detail="服务端未配置音素级评测，请使用文本评测（/tutor/pronounce）",
        )
    try:
        audio = base64.b64decode(body.audio_base64, validate=True)
    except (binascii.Error, ValueError):
        raise HTTPException(status_code=400, detail="音频数据无法解码")
    if len(audio) > settings.max_pronounce_bytes:
        raise HTTPException(status_code=413, detail="音频太长了，请控制在 10 秒内")
    if body.mime not in pronunciation.AZURE_MIME:
        raise HTTPException(status_code=415, detail="只接受 wav 或 ogg/opus 短音频")

    try:
        billing.enforce_child(child_id, "voice")
    except billing.QuotaExceeded as exc:
        raise HTTPException(status_code=402, detail=exc.payload)

    result = await pronunciation.score_audio(body.target, audio, body.mime, body.transcript)
    if result.get("provider") != "azure":
        raise HTTPException(status_code=502, detail="评测服务暂时不可用，请用文本评测")
    svc.record_speech(child_id, body.target, result)
    return result


# ------------------------------------------------------------------ 解码读物
@router.get("/reader")
def reader_list(child_id: str = Depends(_child)) -> dict:
    return svc.reader_list(child_id)


@router.get("/reader/{unit_id}")
def reader_detail(unit_id: str, child_id: str = Depends(_child)) -> dict:
    _limit(f"reader:{child_id}", 120, 3600)
    return svc.reader_get(child_id, unit_id)


class ReaderAnswerIn(BaseModel):
    response: str = ""


@router.post("/reader/{unit_id}/answer")
def reader_answer(unit_id: str, body: ReaderAnswerIn, child_id: str = Depends(_child)) -> dict:
    _limit(f"reader:{child_id}", 120, 3600)
    return svc.reader_answer(child_id, unit_id, body.response)


class RedeemIn(BaseModel):
    code: str = Field(min_length=4, max_length=32)


@router.post("/redeem")
def redeem(body: RedeemIn, p: dict = Depends(_parent)) -> dict:
    """家长输入兑换码：渠道赠送、客服补偿、线下活动都走这条。"""
    from datetime import datetime, timedelta, timezone

    from .db import q1, tx

    code = body.code.strip().upper()
    with tx() as conn:
        row = q1(conn, "SELECT * FROM redeem_codes WHERE code=?", (code,))
        if not row:
            raise HTTPException(status_code=404, detail="兑换码不存在，检查一下拼写")
        if row["used_by"]:
            raise HTTPException(status_code=409, detail="这个兑换码已经被使用过了")
        fam = q1(conn, "SELECT * FROM families WHERE id=?", (p["family_id"],))
        current, exp = billing.effective_plan(fam or {})
        now = datetime.now(timezone.utc)
        base = now
        if exp:
            try:
                parsed = datetime.fromisoformat(exp)
                if parsed.tzinfo is None:
                    parsed = parsed.replace(tzinfo=timezone.utc)
                if parsed > now and current not in ("free",):
                    base = parsed
            except ValueError:
                base = now
        until = base + timedelta(days=int(row["days"]))
        conn.execute(
            "UPDATE families SET plan=?, plan_expires_at=? WHERE id=?",
            (row["plan"], until.isoformat(), p["family_id"]),
        )
        conn.execute(
            "UPDATE redeem_codes SET used_by=?, used_at=? WHERE code=?",
            (p["family_id"], now.isoformat(), code),
        )
        conn.execute(
            "INSERT INTO subscriptions(id, family_id, plan, cycle, amount_cents, provider,"
            " status, started_at, expires_at, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (__import__("uuid").uuid4().hex, p["family_id"], row["plan"], "redeem", 0,
             "redeem", "active", now.isoformat(), until.isoformat(), now.isoformat()),
        )
    return {
        "ok": True,
        "plan": row["plan"],
        "plan_name": billing.PLANS[row["plan"]]["name"],
        "days": row["days"],
        "expires_at": until.isoformat(),
        "entitlement": billing.state(p["family_id"]),
    }


# ------------------------------------------------------------------ 订阅 / 变现
class CheckoutIn(BaseModel):
    plan: str = Field(pattern="^(plus|family)$")
    cycle: str = Field(default="year", pattern="^(month|year)$")


@router.get("/billing/plans")
def billing_plans() -> dict:
    """公开定价：不做登录墙，价格与权益必须能被比较。"""
    return billing.catalog()


@router.get("/billing/me")
def billing_me(p: dict = Depends(_parent)) -> dict:
    return {**billing.state(p["family_id"]), "receipts": billing.receipts(p["family_id"])}


@router.post("/billing/checkout")
def billing_checkout(body: CheckoutIn, p: dict = Depends(_parent)) -> dict:
    """沙箱支付：立即生效、不扣款；真实环境替换为支付回调即可。"""
    _limit(f"checkout:{p['family_id']}", 10, 600)
    try:
        return billing.checkout(p["family_id"], body.plan, body.cycle)
    except ValueError:
        raise HTTPException(status_code=400, detail="套餐或周期不正确")


@router.post("/billing/cancel")
def billing_cancel(p: dict = Depends(_parent)) -> dict:
    return billing.cancel(p["family_id"])


# ------------------------------------------------------------------ 合规
@router.get("/privacy")
def privacy() -> dict:
    """隐私政策的结构化版本：H5 / 客户端 / 家长邮件都能复用同一份文案。"""
    return {
        "version": "2026-12-04",
        "summary": "我们只为学习服务收集最少信息，不做广告投放，不出售数据。",
        "collect": [
            "孩子的小名与年龄（用于匹配内容难度）",
            "作答记录与掌握度（用于安排复习）",
            "发音评分分数（不保存录音）",
        ],
        "never_collect": ["真实姓名、学校、住址", "照片与通讯录", "设备广告标识"],
        "retention": "家长可随时导出或彻底删除，删除后不可恢复。",
        "guardian_rights": ["查看", "导出", "删除", "拒绝进一步处理"],
        "children_rights": "不排名、不公开、不做行为广告；6 岁以下不使用红心/扣分机制。",
    }


@router.get("/parent/export/{child_id}")
def parent_export(child_id: str, p: dict = Depends(_parent)) -> dict:
    _own_child(p["family_id"], child_id)
    return svc.export_child(child_id)


@router.delete("/parent/children/{child_id}")
def parent_delete(child_id: str, p: dict = Depends(_parent)) -> dict:
    _own_child(p["family_id"], child_id)
    return svc.delete_child(child_id)


# ------------------------------------------------------------------ 习惯
@router.post("/habits/intention")
def intention(body: IntentionIn, child_id: str = Depends(_child)) -> dict:
    return svc.set_intention(child_id, body.cue, body.time_of_day, body.days)


# ------------------------------------------------------------------ 家长
@router.get("/parent/overview")
def parent_overview(p: dict = Depends(_parent)) -> dict:
    return svc.parent_overview(p["family_id"])


@router.get("/parent/report/{child_id}")
def parent_report(child_id: str, p: dict = Depends(_parent)) -> dict:
    _own_child(p["family_id"], child_id)
    return svc.weekly_report(child_id)


class AgeIn(BaseModel):
    age: int = Field(ge=3, le=12)


@router.post("/parent/children/{child_id}/age")
def parent_set_age(child_id: str, body: AgeIn, p: dict = Depends(_parent)) -> dict:
    _own_child(p["family_id"], child_id)
    return {"child": svc.update_child_age(child_id, body.age)}


@router.post("/parent/children/{child_id}/goal")
def parent_goal(child_id: str, body: GoalIn, p: dict = Depends(_parent)) -> dict:
    _own_child(p["family_id"], child_id)
    return {"child": svc.set_daily_goal(child_id, body.minutes)}
