"""课程内容模型：加载 JSON 课程库，生成课节与练习题。

内容组织三层：Level（分龄段）→ Unit（主题单元）→ Item（最小可练项）。
每个 Unit 带一条 "I can ..." 可观测目标（西方幼教常用的 learning objective 写法），
而不是模糊的 "学会 XX 单词" —— 这是本项目把西方教育理念落到数据结构的第一层。
"""
from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from functools import lru_cache

from .config import settings

SKILLS = ("listening", "speaking", "vocabulary", "phonics", "reading", "grammar")


@dataclass
class Item:
    id: str
    type: str                       # word | sentence | phonics | dialogue | story
    text: str
    zh: str
    emoji: str = "⭐"
    difficulty: int = 2
    skills: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    distractors: list[str] = field(default_factory=list)
    unit_id: str = ""
    level_id: str = ""
    audio: str = ""

    @property
    def answer(self) -> str:
        """可朗读/可作答的标准答案。拼读条目形如 "c-a-t → cat"，答案取箭头后的单词。"""
        return self.text.split("→")[-1].strip()

    def public(self, include_answer: bool = False) -> dict:
        data = {
            "id": self.id,
            "type": self.type,
            "text": self.text,
            "answer": self.answer,
            "emoji": self.emoji,
            "difficulty": self.difficulty,
            "skills": self.skills,
            "unit_id": self.unit_id,
            "level_id": self.level_id,
        }
        if include_answer:
            data.update({"zh": self.zh, "distractors": self.distractors})
        return data


@dataclass
class ReaderQuestion:
    prompt: str
    prompt_zh: str
    options: list[str]
    answer_index: int
    explain_zh: str = ""


@dataclass
class Reader:
    """解码读物：每个单元一篇，词汇量受控，读完必须回答一道理解题。

    设计依据：阅读不是「认字游戏」，而是「用已知解码未知」。所以短文只用本单元
    及之前的词，题目考的是理解（inference / detail），不是拼写。
    """

    title: str
    title_zh: str
    text: str
    glossary: list[dict] = field(default_factory=list)
    minutes: int = 2
    question: ReaderQuestion | None = None

    @property
    def word_count(self) -> int:
        return len(self.text.split())

    def public(self) -> dict:
        """不含答案与解析：判分只在服务端做。"""
        return {
            "title": self.title,
            "title_zh": self.title_zh,
            "text": self.text,
            "glossary": self.glossary,
            "minutes": self.minutes,
            "word_count": self.word_count,
            "question": {
                "prompt": self.question.prompt,
                "prompt_zh": self.question.prompt_zh,
                "options": self.question.options,
            } if self.question else None,
        }

    def check(self, response: str) -> bool:
        if not self.question:
            return False
        target = self.question.options[self.question.answer_index]
        return response.strip().lower() == target.strip().lower()

    @property
    def answer(self) -> str:
        return self.question.options[self.question.answer_index] if self.question else ""


@dataclass
class Unit:
    id: str
    title: str
    title_zh: str
    theme: str
    can_do: str
    can_do_zh: str
    items: list[Item]
    reader: Reader | None = None


@dataclass
class Level:
    id: str
    name: str
    cefr: str
    age_min: int
    age_max: int
    accent: str
    units: list[Unit]

    def all_items(self) -> list[Item]:
        return [i for u in self.units for i in u.items]


class Curriculum:
    def __init__(self, path=settings.seed_path):
        raw = json.loads(path.read_text(encoding="utf-8"))
        self.levels: list[Level] = []
        self.items: dict[str, Item] = {}
        self.units: dict[str, Unit] = {}
        for lv in raw["levels"]:
            units = []
            for un in lv["units"]:
                items = []
                for it in un["items"]:
                    item = Item(unit_id=un["id"], level_id=lv["id"], **it)
                    items.append(item)
                    self.items[item.id] = item
                raw_reader = un.get("reader")
                reader = (
                    Reader(
                        title=raw_reader["title"],
                        title_zh=raw_reader.get("title_zh", ""),
                        text=raw_reader["text"],
                        glossary=raw_reader.get("glossary", []),
                        minutes=int(raw_reader.get("minutes", 2)),
                        question=ReaderQuestion(**raw_reader["question"]) if raw_reader.get("question") else None,
                    )
                    if raw_reader
                    else None
                )
                unit = Unit(
                    items=items,
                    reader=reader,
                    **{k: un[k] for k in ("id", "title", "title_zh", "theme", "can_do", "can_do_zh")},
                )
                units.append(unit)
                self.units[unit.id] = unit
            self.levels.append(Level(units=units, **{k: lv[k] for k in ("id", "name", "cefr", "age_min", "age_max", "accent")}))

    def level(self, level_id: str) -> Level:
        for lv in self.levels:
            if lv.id == level_id:
                return lv
        return self.levels[0]

    def level_for_age(self, age: int) -> Level:
        for lv in self.levels:
            if lv.age_min <= age <= lv.age_max:
                return lv
        return self.levels[-1] if age > 8 else self.levels[0]

    def item(self, item_id: str) -> Item | None:
        return self.items.get(item_id)

    def reader(self, unit_id: str) -> Reader | None:
        unit = self.units.get(unit_id)
        return unit.reader if unit else None

    def readers(self, level_id: str) -> list[tuple["Unit", Reader]]:
        return [(u, u.reader) for u in self.level(level_id).units if u.reader]

    def unit_of(self, item: Item) -> Unit:
        return self.units[item.unit_id]

    def overview(self, level_id: str, progress: dict[str, int] | None = None) -> dict:
        lv = self.level(level_id)
        progress = progress or {}
        return {
            "id": lv.id,
            "name": lv.name,
            "cefr": lv.cefr,
            "age_range": [lv.age_min, lv.age_max],
            "accent": lv.accent,
            "units": [
                {
                    "id": u.id,
                    "title": u.title,
                    "title_zh": u.title_zh,
                    "theme": u.theme,
                    "can_do": u.can_do,
                    "can_do_zh": u.can_do_zh,
                    "item_count": len(u.items),
                    "mastered": progress.get(u.id, 0),
                }
                for u in lv.units
            ],
        }


@lru_cache(maxsize=1)
def get_curriculum() -> Curriculum:
    return Curriculum()


def build_options(item: Item, curriculum: Curriculum, limit: int = 3) -> list[str]:
    """为选择题生成干扰项：同单元优先，保证难度可控且语境一致。"""
    pool = [i.text for i in curriculum.unit_of(item).items if i.text != item.text and i.type == item.type]
    if len(pool) < limit:
        pool += [i.text for i in curriculum.level(item.level_id).all_items() if i.text != item.text and i.text not in pool]
    random.shuffle(pool)
    return [item.text] + pool[:limit]


def pick_items(
    curriculum: Curriculum,
    level_id: str,
    weak_item_ids: list[str],
    due_item_ids: list[str],
    count: int,
    rng: random.Random | None = None,
) -> list[Item]:
    """组课策略：60% 到期复习 + 25% 薄弱项 + 15% 新内容。

    新内容上限很小，是刻意的：低龄学习者需要「可理解的重复」，
    而不是每天堆新词（i+1 原则）。
    """
    rng = rng or random.Random()
    lv = curriculum.level(level_id)
    due = [curriculum.item(i) for i in due_item_ids if curriculum.item(i)]
    weak = [curriculum.item(i) for i in weak_item_ids if curriculum.item(i)]
    fresh_pool = [i for i in lv.all_items() if i.id not in due_item_ids and i.id not in weak_item_ids]

    n_due = round(count * 0.6)
    n_weak = round(count * 0.25)
    n_new = max(1, count - n_due - n_weak)

    picked: list[Item] = []
    for group in (due, weak):
        group = [i for i in group if i]  # type: ignore[misc]
        rng.shuffle(group)
        picked.extend(group[: max(1, count // 3)])
    rng.shuffle(fresh_pool)
    picked.extend(fresh_pool[:n_new])

    dedup: list[Item] = []
    seen = set()
    for item in picked:
        if item.id not in seen:
            seen.add(item.id)
            dedup.append(item)
    # 不足时用同级别内容补齐，保证课节长度稳定
    for item in lv.all_items():
        if len(dedup) >= count:
            break
        if item.id not in seen:
            seen.add(item.id)
            dedup.append(item)
    return dedup[:count]


def lesson_plan(item_list: list[Item], level: Level) -> list[dict]:
    """把题目编排成 5 段式课节：连接 → 输入 → 注意 → 练习 → 表达 → 复盘。

    对应二语习得里的 PPP + Task-based 混合，以及幼教的 "warm-up / circle time" 节奏。
    """
    if not item_list:
        return []
    age = (level.age_min + level.age_max) / 2
    blocks = [
        ("connect", "热身 Hello", "用问候和一首 8 秒律动把孩子带入英语情境"),
        ("input", "听一听 Look & Listen", "先听后说，建立声音-意义连接"),
        ("notice", "找规律 Notice", "引导发现拼读规则，而不是直接给答案"),
        ("practice", "开口练 Practice", "高成功率的重复检索"),
        ("produce", "我来用 Use it", "在真实任务里产出完整句子"),
        ("reflect", "今天我发现 Reflect", "元认知复盘，强化成长型思维"),
    ]
    n = len(item_list)
    take = [1, max(1, n // 3), 1, max(2, n // 3), 1, 1]
    plan, cursor = [], 0
    for (phase, title, why), k in zip(blocks, take):
        chunk = item_list[cursor: cursor + k] if phase != "reflect" else []
        cursor += k
        plan.append({
            "phase": phase,
            "title": title,
            "why": why,
            "items": [i.public() for i in chunk] if phase not in ("connect", "reflect") else [],
            "minutes": 3 if phase in ("connect", "reflect") else max(2, round((10 if age < 6 else 15 if age < 9 else 20) / 6)),
        })
    return plan


# ---------------------------------------------------------------- 复习三段式

REVIEW_STAGES = {
    "recognize": ("重认", "先把声音和意思重新连起来，降低紧张感"),
    "recall": ("回忆", "不看选项，从记忆里把它取出来"),
    "produce": ("造句", "把它放进一句完整的话里，才算真的会用"),
}


def example_sentence(item: Item) -> str:
    """为词条找一句真实语境例句：优先同单元里包含该词的句子。"""
    unit = get_curriculum().units.get(item.unit_id)
    token = item.answer.lower().strip(".,!?")
    if unit:
        for sib in unit.items:
            if sib.type in ("sentence", "dialogue") and token and token in sib.answer.lower():
                return sib.answer
    if item.type in ("sentence", "dialogue"):
        return item.answer
    return f"I can say '{item.answer}'."


def build_review_steps(items: list[Item], level: Level, produce_limit: int = 2) -> list[dict]:
    """复习课三段式：重认 → 回忆 → 造句。

    为什么按阶段分组而不是逐词三连：
    - 每个阶段内部是同一种认知操作（识别 / 提取 / 产出），切换成本更低；
    - 孩子体验到的坡度是「越做越难但越做越会」，而不是同一个词机械重复三遍。
    """
    age = (level.age_min + level.age_max) / 2
    recall_mode = "type" if age >= 6 else "speak"
    steps: list[dict] = []

    for item in items:
        steps.append({
            "step_id": f"{item.id}:recognize",
            "item_id": item.id,
            "stage": "recognize",
            "stage_title": REVIEW_STAGES["recognize"][0],
            "stage_why": REVIEW_STAGES["recognize"][1],
            "instruction": "听一听，选出你听到的",
            "mode": "choice",
            "emoji": item.emoji,
            "text": item.text,
            "zh": item.zh,
            "prompt": None,
            "options": build_options(item, get_curriculum()),
            "example": None,
        })

    for item in items:
        steps.append({
            "step_id": f"{item.id}:recall",
            "item_id": item.id,
            "stage": "recall",
            "stage_title": REVIEW_STAGES["recall"][0],
            "stage_why": REVIEW_STAGES["recall"][1],
            "instruction": "不看选项，写出它" if recall_mode == "type" else "不看选项，说出它",
            "mode": recall_mode,
            "emoji": item.emoji,
            "text": item.text,
            "zh": item.zh,
            "prompt": f"中文意思：{item.zh}",
            "options": [],
            "example": None,
        })

    for item in items[:produce_limit]:
        steps.append({
            "step_id": f"{item.id}:produce",
            "item_id": item.id,
            "stage": "produce",
            "stage_title": REVIEW_STAGES["produce"][0],
            "stage_why": REVIEW_STAGES["produce"][1],
            "instruction": "用这个词说一句完整的话（至少 3 个词）",
            "mode": "speak",
            "emoji": item.emoji,
            "text": item.text,
            "zh": item.zh,
            "prompt": f"想一想：{item.zh} 可以怎么用？",
            "options": [],
            "scaffold": example_sentence(item),
        })

    return steps


def review_plan() -> list[dict]:
    return [
        {"phase": "recognize", "title": "先认出来", "why": REVIEW_STAGES["recognize"][1], "items": [], "minutes": 1},
        {"phase": "recall", "title": "回忆一下", "why": REVIEW_STAGES["recall"][1], "items": [], "minutes": 2},
        {"phase": "produce", "title": "用它说一句", "why": REVIEW_STAGES["produce"][1], "items": [], "minutes": 2},
    ]
