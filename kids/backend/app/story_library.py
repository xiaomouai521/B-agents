"""故事库：12 篇人工分级故事（seed/stories.json）。

为什么要有「库」而不是全靠大模型：
- 3-5 岁的故事必须**受控词汇 + 短句 + 可预测重复**，模型自由发挥很难稳定做到；
- 睡前故事是每天都要用的东西，不能等 8 秒生成，也不能因为没配 key 就消失；
- 生成式适合「孩子点一个主题想要新的」，库适合「今天就想听一个能听懂的故事」。

所以产品上两条腿：
1. `story_library`（本模块）：免费、即时、分级严格，读完有理解题；
2. `POST /tutor/story`：有 LLM 就用模型按主题生成，否则从库里挑一篇没读过的——
   对外响应结构一致，前端不需要知道背后是谁写的。
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from .curriculum import get_curriculum

SEED = Path(__file__).resolve().parents[1] / "seed" / "stories.json"
THEMES = {
    "adventure": "冒险",
    "animals": "小动物",
    "space": "太空",
    "bedtime": "睡前",
}


@dataclass(frozen=True)
class Question:
    prompt: str
    prompt_zh: str
    options: tuple[str, ...]
    answer_index: int
    explain_zh: str = ""

    @property
    def answer(self) -> str:
        return self.options[self.answer_index]

    def public(self) -> dict:
        return {"prompt": self.prompt, "prompt_zh": self.prompt_zh, "options": list(self.options)}


@dataclass(frozen=True)
class Story:
    id: str
    level: str
    theme: str
    emoji: str
    title: str
    title_zh: str
    paragraphs: tuple[str, ...]
    glossary: tuple[dict, ...]
    questions: tuple[Question, ...]
    minutes: int = 3
    talk: str = ""

    @property
    def text(self) -> str:
        return "\n\n".join(self.paragraphs)

    @property
    def word_count(self) -> int:
        return len(self.text.split())

    def summary(self) -> dict:
        return {
            "id": self.id,
            "level": self.level,
            "theme": self.theme,
            "theme_zh": THEMES.get(self.theme, self.theme),
            "emoji": self.emoji,
            "title": self.title,
            "title_zh": self.title_zh,
            "word_count": self.word_count,
            "minutes": self.minutes,
        }

    def full(self) -> dict:
        return {
            **self.summary(),
            "paragraphs": list(self.paragraphs),
            "text": self.text,
            "glossary": list(self.glossary),
            "questions": [q.public() for q in self.questions],
            "talk": self.talk,
        }


def _load(path: Path = SEED) -> dict[str, Story]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    level_ids = {lv.id for lv in get_curriculum().levels}
    stories: dict[str, Story] = {}
    for row in raw.get("stories", []):
        sid = row["id"]
        if sid in stories:
            raise ValueError(f"故事 id 重复：{sid}")
        if row["level"] not in level_ids:
            raise ValueError(f"故事 {sid} 的级别不存在：{row['level']}")
        if row.get("theme") not in THEMES:
            raise ValueError(f"故事 {sid} 的主题不支持：{row.get('theme')}")
        questions = []
        for q in row.get("questions", []):
            options = tuple(q.get("options", ()))
            if len(options) < 2:
                raise ValueError(f"故事 {sid} 的题目选项太少")
            if not 0 <= int(q.get("answer_index", -1)) < len(options):
                raise ValueError(f"故事 {sid} 的答案下标越界")
            questions.append(
                Question(
                    prompt=q["prompt"],
                    prompt_zh=q.get("prompt_zh", ""),
                    options=options,
                    answer_index=int(q["answer_index"]),
                    explain_zh=q.get("explain_zh", ""),
                )
            )
        if not questions:
            raise ValueError(f"故事 {sid} 没有理解题")
        stories[sid] = Story(
            id=sid,
            level=row["level"],
            theme=row["theme"],
            emoji=row.get("emoji", "📖"),
            title=row["title"],
            title_zh=row.get("title_zh", ""),
            paragraphs=tuple(row.get("paragraphs") or [row.get("text", "")]),
            glossary=tuple(row.get("glossary", ())),
            questions=tuple(questions),
            minutes=int(row.get("minutes", 3)),
            talk=row.get("talk", ""),
        )
    return stories


@lru_cache(maxsize=1)
def library() -> dict[str, Story]:
    return _load()


def for_level(level_id: str, theme: str | None = None) -> list[Story]:
    rows = [s for s in library().values() if s.level == level_id]
    if theme and theme in THEMES:
        rows = [s for s in rows if s.theme == theme]
    return rows


def get(story_id: str) -> Story | None:
    return library().get(story_id)


def themes_for(level_id: str) -> list[dict]:
    have = {s.theme for s in for_level(level_id)}
    return [{"id": t, "label": zh} for t, zh in THEMES.items() if t in have]
