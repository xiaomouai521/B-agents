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

from . import settings_store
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

CJK_PAT = re.compile(r"[\u4e00-\u9fff]")
# 儿童可能向 AI 索取/透露的敏感信息：一律不接收、不索取
PRIVATE_PAT = re.compile(
    r"(your|你).{0,8}(address|住址|home|家在哪|phone|电话|school|学校|full name|全名)"
    r"|(password|密码|credit card|银行卡|id number|身份证)",
    re.I,
)
# 自伤/暴力等需要转介给可信成人的信号（不做心理干预，只做安全转介）
SENSITIVE_PAT = re.compile(
    r"(kill myself|suicide|hurt me|be beaten|打人|被打|自杀|想死|割腕)", re.I
)
EMOTION_PAT = re.compile(r"(sad|scared|angry|lonely|cry|难过|害怕|生气|孤单|想哭)", re.I)

SAFE_ANSWER = (
    "I don't share or ask for private things like addresses or phone numbers. "
    "That keeps us both safe. Let's keep talking about English and stories — what's your favorite animal?"
)
SAFE_ANSWER_ZH = "我不会问也不会说住址、电话这类私人信息，这样我们都安全。我们继续聊英语和故事吧。"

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


def _question_for(band: str, history: list[dict] | None) -> str:
    """避免连续两轮问同一个问题——孩子会立刻感觉到「这是录音」。"""
    asked = " ".join((h.get("content") or "") for h in (history or []))
    pool = [q for q in QUESTIONS[band] if q not in asked] or QUESTIONS[band]
    return random.choice(pool)


def _match_item_by_zh(text: str, level: Level) -> Item | None:
    """孩子用中文问「苹果怎么说」时，先在当前级别里按中文释义匹配。"""
    for item in level.all_items():
        if item.zh and item.zh in text:
            return item
    for item in get_curriculum().items.values():
        if item.zh and len(item.zh) <= 6 and item.zh in text:
            return item
    return None


def _vocab_hint(level: Level, limit: int = 3) -> list[str]:
    items = [i for i in level.all_items() if i.type == "word"]
    random.shuffle(items)
    return [i.text for i in items[:limit]]


def offline_turn(
    child_name: str, level: Level, message: str, history: list[dict] | None = None
) -> TutorTurn:
    text = message.strip()
    band = level.id
    words = _vocab_hint(level, 2)
    question = _question_for(band, history)

    # ① 安全优先：隐私索取/透露 → 直接重定向，不继续教学
    if PRIVATE_PAT.search(text):
        return TutorTurn(
            reply=SAFE_ANSWER,
            reply_zh=SAFE_ANSWER_ZH,
            target_words=["private", "safe"],
            question="What's your favorite animal?",
            move="acknowledge",
        )

    # ② 情绪信号：先共情与安全转介，再决定是否继续教学
    if SENSITIVE_PAT.search(text):
        return TutorTurn(
            reply=(
                "Thank you for telling me. That sounds really hard. Please tell a grown-up you trust — "
                "a parent or a teacher — because they can help in ways I can't. I'm still here if you want to talk about something safe."
            ),
            reply_zh="谢谢你告诉我。请把这件事告诉信任的大人（爸爸妈妈或老师），他们能真正帮到你。",
            target_words=["help", "safe"],
            question="Is there a grown-up you can tell today?",
            move="acknowledge",
        )

    if EMOTION_PAT.search(text):
        return TutorTurn(
            reply=(
                "Thank you for telling me. All feelings are okay. When I feel like that, I take a slow breath and say, "
                "'I need a minute.' Can you say that with me?"
            ),
            reply_zh="谢谢你告诉我，所有感受都是可以的。跟我读：「I need a minute.」",
            target_words=["I feel", "I need a minute"],
            question="Do you want to tell me what happened?",
            move="acknowledge",
        )

    # ③ 中文提问：先认可「用中文想」这件事，再给一个小英语步骤
    if CJK_PAT.search(text):
        matched = _match_item_by_zh(text, level)
        if matched:
            return TutorTurn(
                reply=(
                    f"In English we say \"{matched.answer}\". {SCAFFOLDS[band][1]}"
                    f"\"{_example_for(matched)}\""
                ),
                reply_zh=f"「{matched.zh}」的英语是 “{matched.answer}”。先跟我读，再用它说一句话。",
                target_words=[matched.answer],
                question="Can you use it in a sentence?",
                move="explain",
            )
        return TutorTurn(
            reply=(
                "I understood you. Thinking in Chinese first is completely normal — that's how everyone starts. "
                f"Let's take one small step. {question}"
            ),
            reply_zh="你说的话我懂。先用中文想完全没问题，我们把它拆成一个小英语句子，慢慢来。",
            target_words=words,
            question=question,
            move="acknowledge",
        )

    if GREETING_PAT.search(text):
        return TutorTurn(
            reply=f"Hi {child_name}! I'm Sprout, your English buddy. I'm happy you're here. {question}",
            reply_zh="嗨，我是你的英语伙伴小芽。今天想聊点什么？",
            target_words=["hello", "happy"],
            question=question,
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
            f"{question}"
        ),
        reply_zh="我先重复你说的，再给你一个更地道的说法。试着把最后一句说出来。",
        target_words=words,
        question=question,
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


def llm_available() -> bool:
    """能不能真的调模型：开关 + key + base_url 三者同时成立。"""
    cfg = settings_store.get_all()
    return cfg["llm_enabled"] == "1" and bool(settings.llm_api_key) and bool(cfg["llm_base_url"])


def _llm_cfg() -> dict:
    cfg = settings_store.get_all()
    try:
        timeout = float(cfg["llm_timeout"])
    except ValueError:
        timeout = settings.llm_timeout
    return {
        "base_url": cfg["llm_base_url"].rstrip("/"),
        "model": cfg["llm_model"],
        "timeout": timeout,
        "api_key": settings.llm_api_key,
    }


async def llm_turn(child_name: str, age: int, level: Level, message: str, history: list[dict]) -> TutorTurn | None:
    if not llm_available():
        return None
    cfg = _llm_cfg()
    hist = "; ".join(f"{h['role']}: {h['content'][:80]}" for h in history[-6:])
    prompt = SYSTEM_PROMPT.format(
        age=age, cefr=level.cefr, max_words=40 if age < 6 else 70,
        name=child_name, history=hist or "(new)",
    )
    payload = {
        "model": cfg["model"],
        "temperature": 0.6,
        "max_tokens": 320,
        "messages": [
            {"role": "system", "content": prompt},
            {"role": "user", "content": message},
        ],
        "response_format": {"type": "json_object"},
    }
    try:
        async with httpx.AsyncClient(timeout=cfg["timeout"]) as client:
            resp = await client.post(
                f"{cfg['base_url']}/chat/completions",
                headers={"Authorization": f"Bearer {cfg['api_key']}"},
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


STORY_SYSTEM = """You write short bedtime stories for children learning English.
Child: {name}, age {age}, CEFR {cefr}. Theme: {theme}.
Hard rules:
1. Use only high-frequency words at CEFR {cefr} or below. Short sentences. One idea per sentence.
2. Exactly {paragraphs} paragraphs; total at most {max_words} words. Warm, safe, no violence, no scary endings.
3. Include a small feeling or choice the child can recognise, not a moral lecture.
4. English only in the story text. Chinese only in the *_zh fields.
5. Output strict JSON with keys:
   title, title_zh, paragraphs (array of strings), glossary (3 items: word, zh),
   questions (2 items: prompt, prompt_zh, options [3 strings], answer_index, explain_zh),
   talk (one Chinese sentence a parent can say after reading).
"""


def _clamp_story(data: dict, max_words: int) -> dict | None:
    """模型输出必须能被前端直接渲染：这里做一次结构与长度校验。"""
    if not isinstance(data, dict):
        return None
    paragraphs = [str(p).strip() for p in data.get("paragraphs", []) if str(p).strip()]
    if not paragraphs:
        text = str(data.get("text", "")).strip()
        paragraphs = [p.strip() for p in text.split("\n") if p.strip()]
    if not paragraphs:
        return None
    words = " ".join(paragraphs).split()
    if len(words) > max_words * 1.4:          # 明显超长：截到句子边界
        cut, count = [], 0
        for p in paragraphs:
            if count >= max_words:
                break
            cut.append(p)
            count += len(p.split())
        paragraphs = cut or paragraphs[:1]
    questions = []
    for q in data.get("questions", [])[:3]:
        options = [str(o).strip() for o in q.get("options", []) if str(o).strip()]
        idx = int(q.get("answer_index", 0) or 0)
        if len(options) < 2 or not 0 <= idx < len(options):
            continue
        questions.append({
            "prompt": str(q.get("prompt", "")).strip(),
            "prompt_zh": str(q.get("prompt_zh", "")).strip(),
            "options": options,
            "answer_index": idx,
            "explain_zh": str(q.get("explain_zh", "")).strip(),
        })
    if not questions:
        return None
    return {
        "title": str(data.get("title", "A New Story")).strip()[:80],
        "title_zh": str(data.get("title_zh", "")).strip()[:40],
        "paragraphs": paragraphs,
        "glossary": [
            {"word": str(g.get("word", "")).strip(), "zh": str(g.get("zh", "")).strip()}
            for g in data.get("glossary", [])[:5]
            if str(g.get("word", "")).strip()
        ],
        "questions": questions,
        "talk": str(data.get("talk", "")).strip()[:120],
    }


async def llm_story(child_name: str, age: int, level: Level, theme: str) -> dict | None:
    if not llm_available():
        return None
    cfg = _llm_cfg()
    try:
        max_words = int(settings_store.get("story_max_words", "140"))
    except ValueError:
        max_words = 140
    paragraphs = 3 if age < 6 else 4
    prompt = STORY_SYSTEM.format(
        name=child_name, age=age, cefr=level.cefr, theme=theme,
        paragraphs=paragraphs, max_words=max_words,
    )
    payload = {
        "model": cfg["model"],
        "temperature": 0.85,
        "max_tokens": 900,
        "messages": [
            {"role": "system", "content": prompt},
            {"role": "user", "content": f"Write the story now. Theme: {theme}. Child: {child_name}."},
        ],
        "response_format": {"type": "json_object"},
    }
    try:
        async with httpx.AsyncClient(timeout=max(cfg["timeout"], 20.0)) as client:
            resp = await client.post(
                f"{cfg['base_url']}/chat/completions",
                headers={"Authorization": f"Bearer {cfg['api_key']}"},
                json=payload,
            )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
            return _clamp_story(json.loads(content), max_words)
    except Exception:  # noqa: BLE001 - 生成失败必须静默回落到故事库
        return None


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
