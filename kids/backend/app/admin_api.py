"""运营后台 API（/api/v1/admin）。

为谁做：**一个人运营这个产品**（教研 + 增长 + 客服常常是同一个人）。
所以后台只回答六个问题：现在有多少人、谁在流失、钱收了多少、订阅怎么改、
兑换码发多少、模型调哪个。

鉴权：`POST /admin/login {password}` 换取 `role=admin` 的令牌，密码来自
环境变量 `STARSPROUT_ADMIN_PASSWORD`（默认 `starsprout-admin`，上线必须改）。
管理接口一律不返回孩子的作答原文与对话内容，只看计数与时间——后台越少看到儿童数据越好。
"""
from __future__ import annotations

import secrets
import string
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from . import billing, ratelimit, settings_store
from .config import settings
from .db import q, q1, tx
from .security import current_principal, issue_token

router = APIRouter()

ADMIN_PASSWORD = getattr(settings, "admin_password", "starsprout-admin")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _today() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def _admin(p: dict = Depends(current_principal)) -> dict:
    if p.get("role") != "admin":
        raise HTTPException(status_code=403, detail="需要管理员权限")
    return p


# ------------------------------------------------------------------ 登录
class LoginIn(BaseModel):
    password: str = Field(min_length=1, max_length=128)


@router.post("/login")
def login(body: LoginIn, request: Request) -> dict:
    ip = request.client.host if request.client else "unknown"
    ratelimit.check(f"admin:login:{ip}", 8, 600, settings.rate_limit_enabled)
    if not secrets.compare_digest(body.password, ADMIN_PASSWORD):
        raise HTTPException(status_code=401, detail="后台密码不正确")
    return {
        "token": issue_token({"role": "admin"}),
        "warning": "默认密码仅用于演示，上线前请设置 STARSPROUT_ADMIN_PASSWORD",
        "default_password": ADMIN_PASSWORD == "starsprout-admin",
    }


# ------------------------------------------------------------------ 概览
@router.get("/overview")
def overview(p: dict = Depends(_admin)) -> dict:
    day = _today()
    week_ago = (datetime.now(timezone.utc).date() - timedelta(days=7)).isoformat()
    with tx() as conn:
        one = lambda sql, params=(): (q1(conn, sql, params) or {"n": 0})["n"]  # noqa: E731
        families = one("SELECT COUNT(*) AS n FROM families")
        children = one("SELECT COUNT(*) AS n FROM children")
        new_7d = one("SELECT COUNT(*) AS n FROM families WHERE substr(created_at,1,10) >= ?", (week_ago,))
        active_today = one(
            "SELECT COUNT(DISTINCT child_id) AS n FROM practice_events WHERE substr(created_at,1,10)=?",
            (day,),
        )
        active_7d = one(
            "SELECT COUNT(DISTINCT child_id) AS n FROM practice_events WHERE substr(created_at,1,10) >= ?",
            (week_ago,),
        )
        answers_today = one("SELECT COUNT(*) AS n FROM practice_events WHERE substr(created_at,1,10)=?", (day,))
        answers_total = one("SELECT COUNT(*) AS n FROM practice_events")
        minutes = q1(conn, "SELECT COALESCE(SUM(total_minutes),0) AS n FROM child_state")["n"]
        readers_done = one("SELECT COUNT(*) AS n FROM reader_events")
        stories_read = one("SELECT COUNT(DISTINCT child_id || story_id) AS n FROM story_events")
        ai_stories = one("SELECT COUNT(*) AS n FROM stories")
        chats = one("SELECT COUNT(*) AS n FROM chat_messages WHERE role='child'")
        revenue = q1(conn, "SELECT COALESCE(SUM(amount_cents),0) AS n FROM subscriptions WHERE status='active'")["n"]
        orders = one("SELECT COUNT(*) AS n FROM subscriptions")
        active_subs = one("SELECT COUNT(*) AS n FROM subscriptions WHERE status='active'")
        plans = {
            r["plan"]: r["n"]
            for r in q(conn, "SELECT plan, COUNT(*) AS n FROM families GROUP BY plan")
        }
        codes_total = one("SELECT COUNT(*) AS n FROM redeem_codes")
        codes_used = one("SELECT COUNT(*) AS n FROM redeem_codes WHERE used_by IS NOT NULL")
    return {
        "families": families,
        "children": children,
        "new_families_7d": new_7d,
        "active_today": active_today,
        "active_7d": active_7d,
        "answers_today": answers_today,
        "answers_total": answers_total,
        "minutes_total": round(float(minutes or 0), 1),
        "readers_done": readers_done,
        "stories_read": stories_read,
        "ai_stories": ai_stories,
        "chats": chats,
        "revenue_cents": revenue,
        "orders": orders,
        "active_subscriptions": active_subs,
        "plans": plans,
        "redeem": {"total": codes_total, "used": codes_used},
        "engine": settings_store.llm_status(),
        "sandbox": True,
        "generated_at": _now(),
    }


@router.get("/stats")
def stats(days: int = Query(default=14, ge=3, le=60), p: dict = Depends(_admin)) -> dict:
    """按天的时间序列：作答量、活跃孩子、新增家庭。"""
    today = datetime.now(timezone.utc).date()
    rows = []
    with tx() as conn:
        for i in range(days - 1, -1, -1):
            d = (today - timedelta(days=i)).isoformat()
            answers = q1(conn, "SELECT COUNT(*) AS n FROM practice_events WHERE substr(created_at,1,10)=?", (d,))["n"]
            active = q1(conn, "SELECT COUNT(DISTINCT child_id) AS n FROM practice_events WHERE substr(created_at,1,10)=?", (d,))["n"]
            new_fam = q1(conn, "SELECT COUNT(*) AS n FROM families WHERE substr(created_at,1,10)=?", (d,))["n"]
            revenue = q1(
                conn,
                "SELECT COALESCE(SUM(amount_cents),0) AS n FROM subscriptions WHERE substr(created_at,1,10)=?",
                (d,),
            )["n"]
            rows.append({"day": d, "answers": answers, "active_children": active,
                         "new_families": new_fam, "revenue_cents": revenue})
    return {"days": rows}


# ------------------------------------------------------------------ 用户
@router.get("/families")
def families(
    q_text: str = Query(default="", alias="q", max_length=40),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    p: dict = Depends(_admin),
) -> dict:
    like = f"%{q_text.strip().lower()}%"
    with tx() as conn:
        rows = q(
            conn,
            """SELECT f.id, f.code, f.plan, f.plan_expires_at, f.created_at,
                      (SELECT COUNT(*) FROM children c WHERE c.family_id=f.id) AS children,
                      (SELECT COALESCE(SUM(cs.xp),0) FROM children c
                         JOIN child_state cs ON cs.child_id=c.id WHERE c.family_id=f.id) AS xp
               FROM families f
               WHERE ?='' OR lower(f.code) LIKE ? OR EXISTS (
                    SELECT 1 FROM children c2 WHERE c2.family_id=f.id AND lower(c2.name) LIKE ?)
               ORDER BY f.created_at DESC LIMIT ? OFFSET ?""",
            (q_text.strip(), like, like, limit, offset),
        )
        total = q1(
            conn,
            """SELECT COUNT(*) AS n FROM families f
               WHERE ?='' OR lower(f.code) LIKE ? OR EXISTS (
                    SELECT 1 FROM children c2 WHERE c2.family_id=f.id AND lower(c2.name) LIKE ?)""",
            (q_text.strip(), like, like),
        )["n"]
    for r in rows:
        r["plan_effective"] = billing.effective_plan({"plan": r["plan"], "plan_expires_at": r["plan_expires_at"]})[0]
    return {"families": rows, "total": total, "limit": limit, "offset": offset}


@router.get("/families/{family_id}")
def family_detail(family_id: str, p: dict = Depends(_admin)) -> dict:
    with tx() as conn:
        fam = q1(conn, "SELECT * FROM families WHERE id=?", (family_id,))
        if not fam:
            raise HTTPException(status_code=404, detail="找不到这个家庭")
        kids = q(
            conn,
            """SELECT c.id, c.name, c.age, c.level_id, c.created_at, c.consent_at,
                      cs.xp, cs.streak_current, cs.total_minutes
               FROM children c LEFT JOIN child_state cs ON cs.child_id=c.id
               WHERE c.family_id=? ORDER BY c.created_at""",
            (family_id,),
        )
        subs = q(
            conn,
            "SELECT id, plan, cycle, amount_cents, status, started_at, expires_at"
            " FROM subscriptions WHERE family_id=? ORDER BY created_at DESC LIMIT 20",
            (family_id,),
        )
    return {
        "family": fam,
        "plan_effective": billing.effective_plan(fam)[0],
        "quotas": billing.state(family_id)["quotas"],
        "children": kids,
        "subscriptions": subs,
    }


class PlanIn(BaseModel):
    plan: str = Field(pattern="^(free|plus|family)$")
    days: int = Field(default=365, ge=1, le=3650)


@router.post("/families/{family_id}/plan")
def set_plan(family_id: str, body: PlanIn, p: dict = Depends(_admin)) -> dict:
    """人工开通/延长（客服补偿、渠道赠送、机构试用都走这里）。"""
    with tx() as conn:
        fam = q1(conn, "SELECT * FROM families WHERE id=?", (family_id,))
        if not fam:
            raise HTTPException(status_code=404, detail="找不到这个家庭")
        if body.plan == "free":
            conn.execute("UPDATE families SET plan='free', plan_expires_at=NULL WHERE id=?", (family_id,))
        else:
            until = (
                datetime.now(timezone.utc) + timedelta(days=body.days)
            ).isoformat()
            conn.execute(
                "UPDATE families SET plan=?, plan_expires_at=? WHERE id=?",
                (body.plan, until, family_id),
            )
            conn.execute(
                "INSERT INTO subscriptions(id, family_id, plan, cycle, amount_cents, provider,"
                " status, started_at, expires_at, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (uuid.uuid4().hex, family_id, body.plan, "manual", 0, "admin",
                 "active", _now(), until, _now()),
            )
    return {"ok": True, **billing.state(family_id)}


@router.delete("/families/{family_id}")
def delete_family(family_id: str, p: dict = Depends(_admin)) -> dict:
    """彻底删除：孩子、状态、作答、对话、订阅全部清空（家长请求删除时也能用）。"""
    with tx() as conn:
        kids = [r["id"] for r in q(conn, "SELECT id FROM children WHERE family_id=?", (family_id,))]
        if not kids:
            conn.execute("DELETE FROM families WHERE id=?", (family_id,))
            conn.execute("DELETE FROM subscriptions WHERE family_id=?", (family_id,))
            return {"deleted": True, "children": 0}
        marks = ",".join("?" for _ in kids)
        for table in (
            "practice_events", "item_state", "sessions", "chat_messages", "reader_events",
            "story_events", "speech_samples", "badges", "intentions", "reports", "stories",
        ):
            conn.execute(f"DELETE FROM {table} WHERE child_id IN ({marks})", kids)
        conn.execute(f"DELETE FROM child_state WHERE child_id IN ({marks})", kids)
        conn.execute(f"DELETE FROM children WHERE id IN ({marks})", kids)
        conn.execute("DELETE FROM subscriptions WHERE family_id=?", (family_id,))
        conn.execute("DELETE FROM families WHERE id=?", (family_id,))
    return {"deleted": True, "children": len(kids)}


# ------------------------------------------------------------------ 订单
@router.get("/orders")
def orders(
    status: str = Query(default="", max_length=20),
    limit: int = Query(default=50, ge=1, le=200),
    p: dict = Depends(_admin),
) -> dict:
    with tx() as conn:
        rows = q(
            conn,
            """SELECT s.id, s.family_id, f.code AS family_code, s.plan, s.cycle,
                      s.amount_cents, s.provider, s.status, s.started_at, s.expires_at, s.created_at
               FROM subscriptions s LEFT JOIN families f ON f.id=s.family_id
               WHERE ?='' OR s.status=?
               ORDER BY s.created_at DESC LIMIT ?""",
            (status, status, limit),
        )
        total = q1(conn, "SELECT COALESCE(SUM(amount_cents),0) AS n FROM subscriptions WHERE status='active'")["n"]
        count = q1(conn, "SELECT COUNT(*) AS n FROM subscriptions")["n"]
    return {"orders": rows, "revenue_cents": total, "count": count}


# ------------------------------------------------------------------ 兑换码
ALPHABET = "".join(c for c in string.ascii_uppercase + string.digits if c not in "0O1I")


def _new_code() -> str:
    chunk = lambda: "".join(secrets.choice(ALPHABET) for _ in range(4))  # noqa: E731
    return f"SS-{chunk()}-{chunk()}"


class CodeIn(BaseModel):
    plan: str = Field(default="plus", pattern="^(plus|family)$")
    days: int = Field(default=365, ge=1, le=1095)
    count: int = Field(default=10, ge=1, le=200)
    note: str = Field(default="", max_length=60)


@router.get("/redeem-codes")
def list_codes(limit: int = Query(default=100, ge=1, le=500), p: dict = Depends(_admin)) -> dict:
    with tx() as conn:
        rows = q(
            conn,
            """SELECT r.code, r.plan, r.days, r.note, r.used_by, r.used_at, r.created_at,
                      f.code AS used_family_code
               FROM redeem_codes r LEFT JOIN families f ON f.id=r.used_by
               ORDER BY r.created_at DESC LIMIT ?""",
            (limit,),
        )
        total = q1(conn, "SELECT COUNT(*) AS n FROM redeem_codes")["n"]
        used = q1(conn, "SELECT COUNT(*) AS n FROM redeem_codes WHERE used_by IS NOT NULL")["n"]
    return {"codes": rows, "total": total, "used": used}


@router.post("/redeem-codes")
def create_codes(body: CodeIn, p: dict = Depends(_admin)) -> dict:
    made = []
    with tx() as conn:
        for _ in range(body.count):
            code = _new_code()
            for _retry in range(5):
                if not q1(conn, "SELECT 1 AS x FROM redeem_codes WHERE code=?", (code,)):
                    break
                code = _new_code()
            conn.execute(
                "INSERT INTO redeem_codes(code, plan, days, note, created_at) VALUES (?,?,?,?,?)",
                (code, body.plan, body.days, body.note, _now()),
            )
            made.append(code)
    return {"codes": made, "plan": body.plan, "days": body.days, "count": len(made)}


@router.delete("/redeem-codes/{code}")
def revoke_code(code: str, p: dict = Depends(_admin)) -> dict:
    with tx() as conn:
        row = q1(conn, "SELECT * FROM redeem_codes WHERE code=?", (code.upper(),))
        if not row:
            raise HTTPException(status_code=404, detail="找不到这个兑换码")
        if row["used_by"]:
            raise HTTPException(status_code=409, detail="已使用的兑换码不能撤销")
        conn.execute("DELETE FROM redeem_codes WHERE code=?", (code.upper(),))
    return {"revoked": True, "code": code.upper()}


# ------------------------------------------------------------------ 模型 / 配置
@router.get("/config")
def get_config(p: dict = Depends(_admin)) -> dict:
    return {
        "fields": [
            {"key": k, "label": label, "hint": hint, "secret": secret}
            for k, (label, hint, secret) in settings_store.FIELDS.items()
        ],
        "values": settings_store.get_all(),
        "llm": settings_store.llm_status(),
    }


class ConfigIn(BaseModel):
    values: dict[str, str] = Field(default_factory=dict)


@router.put("/config")
def put_config(body: ConfigIn, p: dict = Depends(_admin)) -> dict:
    allowed = {k: v for k, v in body.values.items() if k in settings_store.FIELDS}
    if not allowed:
        raise HTTPException(status_code=400, detail="没有可更新的配置项")
    values = settings_store.set_many(allowed)
    return {"ok": True, "values": values, "llm": settings_store.llm_status()}


@router.post("/config/test")
async def test_config(p: dict = Depends(_admin)) -> dict:
    """用「写一句 10 个词的故事」验证模型是否真的通——比只 ping 更有意义。"""
    from . import tutor
    from .curriculum import get_curriculum

    status = settings_store.llm_status()
    if not status["configured"]:
        return {"ok": False, "engine": "offline", "detail": "未配置 key 或未启用，当前会回落到离线引擎", "llm": status}
    level = get_curriculum().levels[1]
    sample = await tutor.llm_story("Test", 8, level, "animals")
    if not sample:
        return {"ok": False, "engine": "offline", "detail": "调用失败（超时或返回格式不符），已回落离线引擎", "llm": status}
    return {"ok": True, "engine": "online", "title": sample["title"],
            "paragraphs": len(sample["paragraphs"]), "llm": status}
