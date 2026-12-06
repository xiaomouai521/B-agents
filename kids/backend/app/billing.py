"""订阅与配额：把「免费够用、付费更自由」变成可验证的服务端规则。

三条硬约束（与 docs/04 商业模型一致）：

1. **永不锁学习闭环**：上课、复习、花园、连续天数、11 篇解码读物，免费且不限次。
   3–12 岁的产品如果先锁「今天的学习」，家长感受到的是挟持，不是价值。
2. **只为有边际成本的部分收费**：AI 对话轮数、故事生成、音素级评测、孩子档案数。
   这些要么烧 token / ASR 时长，要么占用运营与客服成本。
3. **配额按家庭算，不按孩子算**：兄弟姐妹不该互相挤压额度。

订阅状态存在 `families.plan` + `families.plan_expires_at`，每次下单写一条
`subscriptions` 流水（金额、周期、渠道），便于对账与退订审计。
本仓库的支付是**沙箱**：`provider="sandbox"` 直接置为已支付，接真实商户号时
只需把 `checkout()` 里生成回执的那一段换成支付回调。
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from .db import q, q1, tx

KINDS = ("chat", "story", "voice", "children")

LABELS = {
    "chat": "AI 对话",
    "story": "故事生成",
    "voice": "音素级评测",
    "children": "孩子档案",
}

# 每天（或总数）的上限：free 给足试用，plus 覆盖一个孩子的日常，family 覆盖多娃
PLANS: dict[str, dict] = {
    "free": {
        "id": "free",
        "name": "Free",
        "name_zh": "免费版",
        "tagline": "先把习惯养起来，再谈付费",
        "price": {"month": 0, "year": 0},
        "quota": {"chat": 8, "story": 1, "voice": 5, "children": 1},
        "features": [
            "全部课程、复习与花园，不限次",
            "11 篇解码读物 + 理解题",
            "AI 导师每天 8 轮",
            "每周家长报告",
        ],
        "recommended": False,
    },
    "plus": {
        "id": "plus",
        "name": "Plus",
        "name_zh": "进阶版",
        "tagline": "一个孩子，认真学一年",
        "price": {"month": 1990, "year": 19900},   # 分：¥19.9 / ¥199
        "quota": {"chat": 40, "story": 5, "voice": 40, "children": 3},
        "features": [
            "AI 导师每天 40 轮，随时追问",
            "音素级发音评测（θ / r / l 这类难点能指出来）",
            "每天 5 个定制故事",
            "最多 3 个孩子档案",
            "年付省两个月（¥199 / 年）",
        ],
        "recommended": True,
    },
    "family": {
        "id": "family",
        "name": "Family",
        "name_zh": "家庭版",
        "tagline": "兄弟姐妹各学各的，家长看一份总览",
        "price": {"month": 3990, "year": 39900},   # 分：¥39.9 / ¥399
        "quota": {"chat": 120, "story": 20, "voice": 120, "children": 5},
        "features": [
            "AI 导师每天 120 轮（全家共享）",
            "最多 5 个孩子档案，进度互不干扰",
            "每个孩子独立周报 + 家庭合集",
            "音素级发音评测全家可用",
            "年付 ¥399 / 年",
        ],
        "recommended": False,
    },
}

CYCLES = {"month": 30, "year": 365}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _parse(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value)
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


class QuotaExceeded(Exception):
    """配额用尽：接口层转成 402，并带上「升级能多得到什么」。"""

    def __init__(self, kind: str, used: int, limit: int, plan: str) -> None:
        self.kind = kind
        self.used = used
        self.limit = limit
        self.plan = plan
        next_plan = "plus" if plan == "free" else "family"
        target = PLANS.get(next_plan, PLANS["plus"])
        self.payload = {
            "code": "quota_exceeded",
            "kind": kind,
            "label": LABELS.get(kind, kind),
            "used": used,
            "limit": limit,
            "plan": plan,
            "message": f"今天的{LABELS.get(kind, kind)}已经用完啦（{used}/{limit}）",
            "hint": "学习闭环不受影响：课程、复习、花园随时都能继续。",
            "upgrade": {
                "plan": next_plan,
                "name": target["name"],
                "price_year": target["price"]["year"],
                "limit": target["quota"][kind],
                "url": "#/plans",
            },
        }
        super().__init__(self.payload["message"])


# ------------------------------------------------------------------ 目录
def catalog() -> dict:
    """公开定价页数据：H5、客户端、落地页共用一份，避免三处价格打架。"""
    return {
        "currency": "CNY",
        "plans": [PLANS[k] for k in ("free", "plus", "family")],
        "cycles": [
            {"id": "month", "name": "月付", "days": CYCLES["month"]},
            {"id": "year", "name": "年付", "days": CYCLES["year"]},
        ],
        "sandbox": True,
        "note": "演示环境的支付为沙箱：下单立即生效，不产生真实扣款。",
    }


def effective_plan(row: dict) -> tuple[str, str | None]:
    """把「声明方案 + 到期时间」折算成今天真正可用的方案。"""
    plan = row.get("plan") or "free"
    exp = row.get("plan_expires_at")
    if plan not in PLANS or plan == "free":
        return "free", exp
    until = _parse(exp)
    if until is None or until <= _now():
        return "free", exp
    return plan, exp


# ------------------------------------------------------------------ 用量
def _used(conn, family_id: str, kind: str, day: str) -> int:
    if kind == "children":
        row = q1(conn, "SELECT COUNT(*) AS n FROM children WHERE family_id=?", (family_id,))
        return int(row["n"]) if row else 0
    if kind == "chat":
        row = q1(
            conn,
            "SELECT COUNT(*) AS n FROM chat_messages m JOIN children c ON c.id = m.child_id"
            " WHERE c.family_id=? AND m.role='child' AND substr(m.created_at,1,10)=?",
            (family_id, day),
        )
        return int(row["n"]) if row else 0
    if kind == "story":
        row = q1(
            conn,
            "SELECT COUNT(*) AS n FROM stories s JOIN children c ON c.id = s.child_id"
            " WHERE c.family_id=? AND substr(s.created_at,1,10)=?",
            (family_id, day),
        )
        return int(row["n"]) if row else 0
    if kind == "voice":
        # 只有真正调用了音素级评测才计次（文本评测免费）
        row = q1(
            conn,
            "SELECT COUNT(*) AS n FROM speech_samples s JOIN children c ON c.id = s.child_id"
            " WHERE c.family_id=? AND substr(s.created_at,1,10)=?",
            (family_id, day),
        )
        return int(row["n"]) if row else 0
    return 0


def _limits(plan: str) -> dict:
    return PLANS.get(plan, PLANS["free"])["quota"]


def state(family_id: str) -> dict:
    """当前方案 + 每项配额用了多少（前端据此显示「还剩 3 轮」）。"""
    day = _now().date().isoformat()
    with tx() as conn:
        row = q1(conn, "SELECT * FROM families WHERE id=?", (family_id,))
        if not row:
            raise KeyError(family_id)
        plan, exp = effective_plan(row)
        limits = _limits(plan)
        items = []
        for kind in KINDS:
            used = _used(conn, family_id, kind, day)
            items.append({
                "kind": kind,
                "label": LABELS[kind],
                "used": used,
                "limit": limits[kind],
                "left": max(0, limits[kind] - used),
                "period": "total" if kind == "children" else "day",
            })
    return {
        "plan": plan,
        "plan_name": PLANS[plan]["name"],
        "expires_at": exp,
        "days_left": _days_left(exp),
        "quotas": items,
        "catalog": {k: PLANS[k]["price"] for k in PLANS},
    }


def _days_left(exp: str | None) -> int:
    until = _parse(exp)
    if not until:
        return 0
    return max(0, (until - _now()).days)


# ------------------------------------------------------------------ 拦截
def enforce(family_id: str, kind: str, conn=None) -> None:
    """唯一配额判定点：超过即抛 QuotaExceeded，调用方转 402。

    导入方统一走这里，避免「某个入口忘了拦住」——之前对话限额就是因为
    在线/离线两条路径各写一份而漏掉过一次。
    """
    day = _now().date().isoformat()

    def _check(c) -> None:
        row = q1(c, "SELECT * FROM families WHERE id=?", (family_id,))
        if not row:
            return
        plan, _ = effective_plan(row)
        limit = _limits(plan).get(kind, 0)
        used = _used(c, family_id, kind, day)
        if used >= limit:
            raise QuotaExceeded(kind, used, limit, plan)

    if conn is not None:
        _check(conn)
    else:
        with tx() as c:
            _check(c)


def enforce_child(child_id: str, kind: str, conn=None) -> None:
    """按孩子定位家庭再判配额（对话/故事的调用方只有 child_id）。"""
    def _fam(c) -> str | None:
        row = q1(c, "SELECT family_id FROM children WHERE id=?", (child_id,))
        return row["family_id"] if row else None

    if conn is not None:
        fid = _fam(conn)
    else:
        with tx() as c:
            fid = _fam(c)
    if fid:
        enforce(fid, kind, conn)


# ------------------------------------------------------------------ 订阅
def checkout(family_id: str, plan: str, cycle: str, provider: str = "sandbox") -> dict:
    plan = (plan or "").strip().lower()
    cycle = (cycle or "year").strip().lower()
    if plan not in ("plus", "family"):
        raise ValueError("plan")
    if cycle not in CYCLES:
        raise ValueError("cycle")

    amount = PLANS[plan]["price"][cycle]
    start = _now()
    until = start + timedelta(days=CYCLES[cycle])
    sid = uuid.uuid4().hex
    with tx() as conn:
        row = q1(conn, "SELECT * FROM families WHERE id=?", (family_id,))
        if not row:
            raise KeyError(family_id)
        conn.execute(
            "INSERT INTO subscriptions(id, family_id, plan, cycle, amount_cents, provider,"
            " status, started_at, expires_at, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (sid, family_id, plan, cycle, amount, provider, "active",
             start.isoformat(), until.isoformat(), start.isoformat()),
        )
        conn.execute(
            "UPDATE families SET plan=?, plan_expires_at=? WHERE id=?",
            (plan, until.isoformat(), family_id),
        )
    return {
        "receipt_id": sid,
        "plan": plan,
        "plan_name": PLANS[plan]["name"],
        "cycle": cycle,
        "amount_cents": amount,
        "provider": provider,
        "sandbox": provider == "sandbox",
        "started_at": start.isoformat(),
        "expires_at": until.isoformat(),
        "entitlement": state(family_id),
    }


def cancel(family_id: str) -> dict:
    """退订：立即回到免费版（演示环境）；真实支付应改为「到期不续」。"""
    with tx() as conn:
        conn.execute(
            "UPDATE subscriptions SET status='canceled' WHERE family_id=? AND status='active'",
            (family_id,),
        )
        conn.execute(
            "UPDATE families SET plan='free', plan_expires_at=NULL WHERE id=?", (family_id,)
        )
    return state(family_id)


def receipts(family_id: str) -> list[dict]:
    with tx() as conn:
        rows = q(
            conn,
            "SELECT id, plan, cycle, amount_cents, provider, status, started_at, expires_at"
            " FROM subscriptions WHERE family_id=? ORDER BY created_at DESC LIMIT 24",
            (family_id,),
        )
    return [
        {
            "id": r["id"],
            "plan": r["plan"],
            "plan_name": PLANS.get(r["plan"], PLANS["free"])["name"],
            "cycle": r["cycle"],
            "amount_cents": r["amount_cents"],
            "provider": r["provider"],
            "status": r["status"],
            "started_at": r["started_at"],
            "expires_at": r["expires_at"],
        }
        for r in rows
    ]
