"""HTTP API（/api/v1）。路由只负责鉴权、校验与序列化。"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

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


class AnswerIn(BaseModel):
    item_id: str
    response: str = ""
    mode: str = "choice"          # choice | type | speak | listen
    latency_ms: int | None = None
    hint_used: bool = False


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
    _limit(f"family:new:{_ip(request)}", 20, 3600)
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
    child = svc.create_child(p["family_id"], body.name, body.age, body.daily_goal, body.avatar)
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
    return svc.me_state(child_id)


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
    return svc.answer(
        child_id, session_id, body.item_id, body.response, body.mode, body.latency_ms, body.hint_used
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
def tutor_story(body: StoryIn, child_id: str = Depends(_child)) -> dict:
    _limit(f"story:{child_id}", 20, 3600)
    return svc.story(child_id, body.theme)


@router.get("/tutor/daily-card")
def tutor_daily(child_id: str = Depends(_child)) -> dict:
    return svc.daily_card(child_id)


@router.post("/tutor/pronounce")
def tutor_pronounce(body: PronounceIn, child_id: str = Depends(_child)) -> dict:
    from .tutor import score_pronunciation
    return score_pronunciation(body.target, body.transcript)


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


@router.post("/parent/children/{child_id}/goal")
def parent_goal(child_id: str, body: GoalIn, p: dict = Depends(_parent)) -> dict:
    _own_child(p["family_id"], child_id)
    return {"child": svc.set_daily_goal(child_id, body.minutes)}
