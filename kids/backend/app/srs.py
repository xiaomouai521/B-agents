"""间隔复习调度（FSRS 简化实现）。

为什么不是简单的 Leitner 盒子：
1. 儿童注意力与遗忘曲线差异大，按「记忆稳定度 S」而不是固定天数排程，能在
   保证 90% 回忆率的前提下把每日复习量压到最低（3-12 岁单次专注窗口很短）。
2. 复习必须「检索」而不是「重看」，因此调度只接受作答结果作为输入。
3. 允许 lapse（遗忘）快速回收，但不惩罚孩子——只调整间隔，不扣 XP。

公式参考 FSRS-4.5 的思路做了工程化裁剪：可解释、可测试、参数少。
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

DECAY = -0.5
FACTOR = 19 / 81          # FSRS 常数
TARGET_RETENTION = 0.90
MIN_STABILITY = 0.35
MAX_STABILITY = 365.0


def _now() -> datetime:
    return datetime.now(timezone.utc)


def retrievability(stability: float, elapsed_days: float) -> float:
    if stability <= 0:
        return 0.0
    return (1 + FACTOR * max(elapsed_days, 0) / stability) ** DECAY


@dataclass
class Card:
    stability: float = 0.0
    difficulty: float = 5.0
    reps: int = 0
    lapses: int = 0
    due_at: str | None = None
    # 上一次真正检索成功的时间：间隔增长必须按「距上次复习多久」算，
    # 否则准时复习时 elapsed 永远是 0，间隔会永久卡在初始值。
    last_review_at: str | None = None

    @property
    def is_new(self) -> bool:
        return self.reps == 0


# 四个等级：0=again 1=hard 2=good 3=easy
_INIT_STABILITY = {0: 0.30, 1: 0.70, 2: 1.60, 3: 3.20}
_INIT_DIFFICULTY = {0: 7.4, 1: 6.4, 2: 5.2, 3: 4.2}
_GRADE_GAIN = {0: 0.0, 1: 0.55, 2: 1.0, 3: 1.35}


def grade_from_answer(correct: bool, latency_ms: int | None, hint_used: bool) -> int:
    """把「答对/答错 + 反应时 + 是否用提示」映射为记忆等级。

    反应时是隐含的熟练度信号：同样答对，慢 4 秒以上说明还没自动化。
    """
    if not correct:
        return 0
    fast = latency_ms is not None and latency_ms <= 4000
    slow = latency_ms is not None and latency_ms >= 12000
    if hint_used or slow:
        return 1
    return 3 if fast else 2


def review(card: Card, grade: int, now: datetime | None = None) -> Card:
    """执行一次复习，返回更新后的卡片（不修改原对象）。"""
    now = now or _now()
    grade = max(0, min(3, grade))

    if card.is_new:
        stability = _INIT_STABILITY[grade]
        difficulty = _INIT_DIFFICULTY[grade]
        lapses = 0
    else:
        difficulty = card.difficulty + (3.2 - grade) * 0.32
        difficulty = min(10.0, max(1.0, difficulty))

        if grade == 0:
            stability = max(MIN_STABILITY, card.stability * 0.28)
            lapses = card.lapses + 1
        else:
            elapsed = 0.0
            stamp = card.last_review_at or card.due_at
            if stamp:
                try:
                    then = datetime.fromisoformat(stamp)
                    # 旧库/手工导入的时间可能没有时区，统一按 UTC 处理，避免 aware-naive 相减报错
                    if then.tzinfo is None:
                        then = then.replace(tzinfo=now.tzinfo or timezone.utc)
                    elapsed = max(0.0, (now - then).total_seconds() / 86400)
                except ValueError:
                    elapsed = 0.0
            r = retrievability(card.stability, elapsed)
            gain = (
                1
                + _GRADE_GAIN[grade]
                * (11 - difficulty)
                * (card.stability ** -0.18)
                * (2.7183 ** (2.4 * (1 - r)) - 1)
                * 0.35
            )
            stability = max(card.stability * 0.9, card.stability * gain)
            lapses = card.lapses

    stability = min(MAX_STABILITY, max(MIN_STABILITY, stability))
    # 目标保持 90% 回忆率对应的间隔（天）
    interval_days = stability * (TARGET_RETENTION ** (1 / DECAY) - 1) / FACTOR
    interval_days = max(0.02, min(interval_days, MAX_STABILITY))
    due = now + timedelta(days=interval_days)

    return Card(
        stability=stability,
        difficulty=difficulty,
        reps=card.reps + 1,
        lapses=lapses,
        due_at=due.isoformat(),
        last_review_at=now.isoformat(),
    )


def priority(card: Card, now: datetime | None = None) -> float:
    """复习队列排序分：越高越优先。

    新卡给固定中优先级，让「新内容」和「到期复习」混合出现，
    避免孩子连续三天只做旧词（interleaving 但保留可预测的节奏）。
    """
    now = now or _now()
    if card.is_new:
        return 55.0
    if not card.due_at:
        return 60.0
    due = datetime.fromisoformat(card.due_at)
    overdue_days = (now - due).total_seconds() / 86400
    urgency = 50 + min(45, overdue_days * 12)
    fragile = 25 * (1 - retrievability(card.stability, max(overdue_days, 0)))
    return urgency + fragile
