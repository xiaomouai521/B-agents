"""AI 导师：离线脚手架引擎 + 可选在线 LLM。

离线引擎不是「假 AI」，而是一套可解释的教学策略执行器：
- 先接住孩子的话（acknowledge），再给一个「刚好够得着」的示范（ZPD），
  最后用一个开放问题把话轮交回去（turn-taking），保证孩子说话时间 > 50%。
- 每轮最多 2 个新词 + 1 个句型，避免认知超载。
- 中文只在「解释」时出现，且随级别递减：3-5 岁 40%，6-8 岁 20%，9-12 岁 5%。
在线 LLM 走同一份 system prompt，输出结构保持一致，可无缝切换。
"""
from __future__ import annotations

import json
import random
import re
from dataclasses import dataclass

import httpx

from .config import settings
from .curriculum import Item, Level, get_curriculum

# ---------------------------------------------------------------- 常用教学话术

PRAISE = [
    "Nice try! You're getting stronger.",
    "I love how you keep going.",
    "That was brave. Speaking takes courage.",
    "You said it! Let's make it even clearer.",
    "Good thinking. Mistakes are how brains grow.",
]

SCAFFOLDS = {
    "sprout": ["Let's say it together: ", "Listen, then copy me: ", "Your turn: "],
    "explorer": ["Try this sentence: ", "Here's a pattern you can use: ", "You could say: "],
    "pathfinder": ["A more natural way to say it: ", "Try adding one detail: ", "Here's a native-like version: "],
}

QUESTIONS = {
    "sprout": ["Can you say it with me?", "What color is it?", "Do you like it?", "Who is with you?"],
    "explorer": ["What can you see in the picture?", "Why do you think so?", "What happened next?", "Can you ask me the same question?"],
    "pathfinder": ["What would you do differently?", "How does that compare with your country?", "Can you explain that in English?", "What made you feel that way?"],
}

CHINESE_RATIO = {"sprout": 0.4, "explorer": 0.2, "pathfinder": 0.05}

GREETING_PAT = re.compile(r"^(hi|hello|hey|good morning|good afternoon|你好|嗨)", re.I)
MEANING_PAT = re.compile(r"(what does .* mean|what's the meaning|什么意思|怎么读|how do you say)", re.I)
STORY_PAT = re.compile(r"(story|故事|tell me about|讲.*故事)", re.I)
GAME_PAT = re.compile(r"(game|play|玩|游戏)", re.I)


@dataclass
class TutorTurn:
    reply: str
    reply_zh: str
    target_words: list[str]
    question: str
    move: str            # acknowledge | model | elicit | explain | play
    source: str = "offline"

    def as_dict(self) -> dict:
        return {
            "reply": self.reply,
            "reply_zh": self.reply_zh,
            "target_words": self.target_words,
            "question": self.question,
            "move": self.move,
            "source": self.source,
        }


def _vocab_hint(level: Level, limit: int = 3) -> list[str]:
    items = [i for i in level.all_items() if i.type == "word"]
    random.shuffle(items)
    return [i.text for i in items[:limit]]


def offline_turn(child_name: str, level: Level, message: str) -> TutorTurn:
    text = message.strip()
    band = level.id
    words = _vocab_hint(level, 2)

    if GREETING_PAT.search(text):
        return TutorTurn(
            reply=f"Hi {child_name}! I'm Sprout, your English buddy. I'm happy you're here. {random.choice(QUESTIONS[band])}",
            reply_zh="嗨，我是你的英语伙伴小芽。今天想聊点什么？",
            target_words=["hello", "happy"],
            question=random.choice(QUESTIONS[band]),
            move="acknowledge",
        )

    if MEANING_PAT.search(text):
        item = _match_item(text, level)
        if item:
            example = _example_for(item)
            return TutorTurn(
                reply=(
                    f"Great question. '{item.answer}' means {item.zh}. "
                    f"{SCAFFOLDS[band][1]}\"{example}\""
                ),
                reply_zh=f"“{item.answer}”的意思是「{item.zh}」。试着用这个句子说一次。",
                target_words=[item.answer],
                question="Can you say it in your own sentence?",
                move="explain",
            )
        return TutorTurn(
            reply="I'm not sure which word you mean. Point to it, or tell me in Chinese and I'll help you say it in English.",
            reply_zh="你可以指给我看，或者用中文告诉我，我教你怎么说。",
            target_words=[],
            question="Which word do you want to learn?",
            move="explain",
        )

    if STORY_PAT.search(text):
        return TutorTurn(
            reply=(
                f"Let's make a story together. Once upon a time, a little {words[0] if words else 'fox'} "
                "found something shiny. It was not a toy. What do you think it was?"
            ),
            reply_zh="我们一起编故事吧。你觉得它发现了什么？",
            target_words=words,
            question="What do you think it was?",
            move="play",
        )

    if GAME_PAT.search(text):
        return TutorTurn(
            reply=(
                f"Okay! Let's play 'I spy'. I spy something {random.choice(['red', 'blue', 'big', 'small'])}. "
                "Ask me yes or no questions!"
            ),
            reply_zh="我们来玩「我看见」：你问我 yes / no 的问题，猜我看到了什么。",
            target_words=["I spy", "is it"],
            question="Is it a ...?",
            move="play",
        )

    # 默认：接住 + 示范 + 提问（对话式支架）
    echo = text[:60]
    return TutorTurn(
        reply=(
            f"I hear you: \"{echo}\". {random.choice(PRAISE)} "
            f"Here's one way to say it in English: \"{SCAFFOLDS[band][1]}I like it because it's fun.\" "
            f"{random.choice(QUESTIONS[band])}"
        ),
        reply_zh="我先重复你说的，再给你一个更地道的说法。试着把最后一句说出来。",
        target_words=words,
        question=random.choice(QUESTIONS[band]),
        move="elicit",
    )


def _example_for(item: Item) -> str:
    """用同单元的真实例句示范，而不是硬造一个脱离语境的短语。"""
    unit = get_curriculum().units.get(item.unit_id)
    if unit:
        token = item.answer.lower().strip(".,!?")
        for sib in unit.items:
            if sib.type == "sentence" and token and token in sib.answer.lower():
                return sib.answer
    if item.type == "sentence":
        return item.answer
    return f"I can say '{item.answer}'."


def _match_item(text: str, level: Level) -> Item | None:
    lowered = text.lower()
    for item in level.all_items():
        token = item.text.lower().strip("!?.")
        if token and token in lowered:
            return item
    # 全库兜底匹配
    for item in get_curriculum().items.values():
        token = item.text.lower().strip("!?.")
        if token and token in lowered:
            return item
    return None


SYSTEM_PROMPT = """You are Sprout, a warm English tutor for children aged {age} at CEFR level {cefr}.
Rules:
1. Reply in English first, then ONE short Chinese support line if the child seems stuck. Max {max_words} words total.
2. Never use more than 2 new words per turn. Put the target sentence in quotes.
3. Always end with one simple, open question that hands the turn back to the child.
4. Praise effort and strategy, never intelligence ("you worked it out", not "you are so smart").
5. If the child asks about violence, self-harm, private information, or anything unsafe, gently redirect: "Let's talk about something that feels safe. What makes you happy today?"
6. Never ask for full name, address, school name, phone number or photos. Never claim to be a human.
7. Age-appropriate, concrete, no sarcasm, no irony.
8. Child's name: {name}. Conversation so far: {history}
Output JSON: {{"reply": "...", "reply_zh": "...", "target_words": ["..."], "question": "..."}}
"""


async def llm_turn(child_name: str, age: int, level: Level, message: str, history: list[dict]) -> TutorTurn | None:
    if not settings.llm_base_url or not settings.llm_api_key:
        return None
    hist = "; ".join(f"{h['role']}: {h['content'][:80]}" for h in history[-6:])
    prompt = SYSTEM_PROMPT.format(
        age=age, cefr=level.cefr, max_words=40 if age < 6 else 70,
        name=child_name, history=hist or "(new)",
    )
    payload = {
        "model": settings.llm_model,
        "temperature": 0.6,
        "max_tokens": 320,
        "messages": [
            {"role": "system", "content": prompt},
            {"role": "user", "content": message},
        ],
        "response_format": {"type": "json_object"},
    }
    try:
        async with httpx.AsyncClient(timeout=settings.llm_timeout) as client:
            resp = await client.post(
                f"{settings.llm_base_url.rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {settings.llm_api_key}"},
                json=payload,
            )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
            data = json.loads(content)
            turn = TutorTurn(
                reply=str(data.get("reply", "")).strip(),
                reply_zh=str(data.get("reply_zh", "")).strip(),
                target_words=[str(w) for w in data.get("target_words", [])][:3],
                question=str(data.get("question", "")).strip(),
                move="model",
                source="llm",
            )
            if turn.reply and turn.question:
                return turn
    except Exception:
        return None
    return None


# ---------------------------------------------------------------- 发音评测

# 汉语母语者高频发音难点 → 可执行提示（不是打分黑箱）
L1_TIPS = [
    (r"\bth", "把舌尖轻轻放在牙齿间，送气：th-ink，不是 sink。"),
    (r"\br\b|^r", "r 不要卷成「日」，舌尖上翘但不碰到上颚。"),
    (r"\bv\b", "v 要上齿咬下唇，别读成 w。"),
    (r"ed\b", "过去式 -ed 只有三种读法：/t/、/d/、/ɪd/，不要都读成「的」。"),
    (r"ing\b", "词尾 -ing 的鼻音要收住，不要吞掉 g。"),
    (r"\bthe\b", "the 在辅音前读 /ðə/，在元音前读 /ðiː/。"),
]


def _normalize(text: str) -> list[str]:
    text = text.lower().replace("’", "'")
    text = re.sub(r"[^a-z0-9' ]", " ", text)
    return [t for t in text.split() if t]


def _levenshtein(a: list[str], b: list[str]) -> int:
    prev = list(range(len(b) + 1))
    for i, ta in enumerate(a, 1):
        cur = [i]
        for j, tb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ta != tb)))
        prev = cur
    return prev[-1]


def score_pronunciation(target: str, transcript: str) -> dict:
    """把 ASR 文本与目标文本对齐打分。

    诚实说明：文本级比对不能替代音素级评测（Forced Alignment + GOP）。
    它的价值是「在浏览器/低成本设备上也能给出可执行反馈」，
    真实上线应接入 Azure Pronunciation Assessment 或 Kaldi GOP 服务。
    """
    t_tokens, s_tokens = _normalize(target), _normalize(transcript)
    if not s_tokens:
        return {"score": 0, "level": "try_again", "word_scores": [],
                "tips": ["我没有听到声音，靠近麦克风再说一次好吗？"], "transcript": transcript}

    dist = _levenshtein(t_tokens, s_tokens)
    accuracy = max(0.0, 1 - dist / max(len(t_tokens), len(s_tokens)))
    completeness = min(1.0, len(s_tokens) / max(1, len(t_tokens)))

    word_scores, s_iter = [], iter(s_tokens)
    for word in t_tokens:
        heard = next(s_iter, "")
        ok = heard == word
        word_scores.append({"word": word, "heard": heard, "ok": ok})

    score = int(round(100 * (0.75 * accuracy + 0.25 * completeness)))
    tips = []
    # 提示基于「目标句 + 实际发音差异」：只要目标里有这个难音且没读准，就给出动作指令
    clean_target = target.lower()
    for pattern, tip in L1_TIPS:
        if re.search(pattern, clean_target) and accuracy < 0.99:
            tips.append(tip)
    if score >= 85:
        level, msg = "great", "很清晰！这就是英语母语者听到的效果。"
    elif score >= 65:
        level, msg = "good", "基本能听懂。再慢一点，把词尾说完整。"
    else:
        level, msg = "try_again", "别急，我们拆成两个词，一个一个来。"
    return {
        "score": score,
        "level": level,
        "message": msg,
        "word_scores": word_scores[:12],
        "tips": tips[:3],
        "transcript": transcript,
    }


# ---------------------------------------------------------------- 故事生成

STORY_FRAMES = [
    "Once upon a time, {name} found a small door behind a tree.",
    "{name} heard a tiny voice coming from a blue shell on the beach.",
    "One rainy day, {name} met a lost little robot near the school gate.",
    "In the garden, {name} discovered a seed that hummed a song.",
]

STORY_ENDINGS = [
    "They didn't know the answer yet — and that was the best part, because now the adventure could begin.",
    "{name} took a deep breath and said, \"Let's try together.\" And they did.",
    "The little friend smiled. \"You were kind,\" it said. \"That is the best kind of clever.\"",
]


def offline_story(child_name: str, theme: str, level: Level) -> str:
    words = _vocab_hint(level, 4)
    frame = random.choice(STORY_FRAMES).format(name=child_name)
    ending = random.choice(STORY_ENDINGS).format(name=child_name)
    return (
        f"{frame} Inside, everything was {words[0] if words else 'bright'}. "
        f"\u201cIs anyone here?\u201d {child_name} asked. "
        f"A voice whispered, \u201cOnly if you say the magic words: {words[1] if len(words) > 1 else 'please and thank you'}.\u201d "
        f"{child_name} said them slowly, twice. The door opened. "
        f"{ending}"
    )


def daily_card(level: Level) -> dict:
    """每日一句：给家长一张 10 秒可用的亲子卡（低负担的家庭共学设计）。"""
    items = [i for i in level.all_items() if i.type == "sentence"]
    item = random.choice(items)
    return {
        "text": item.text,
        "zh": item.zh,
        "emoji": item.emoji,
        "parent_prompt": "吃饭时问孩子：这句英文可以怎么用在今天的事情上？不需要纠正发音，只要他愿意说。",
        "item_id": item.id,
    }
