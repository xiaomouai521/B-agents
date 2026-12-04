"""发音评测抽象层。

三个提供方，统一输出契约，前端无需感知：

| provider | 输入 | 精度 | 依赖 |
|---|---|---|---|
| `text`（默认） | ASR 转写文本 | 低：只能判断词是否被识别 | 无 |
| `azure` | 短音频（wav / ogg-opus） | 中高：音素级 GOP、流利度、完整度 | Azure Speech key + region |
| 自建（未来） | 音频 | 高 | Kaldi/Whisper + GOP 微调 |

设计原则：
1. **可降级**：云端不可用/未配置时自动回落文本评测，孩子端不报错；
2. **不落盘**：音频只在内存中转发，不写数据库、不进日志；
3. **可解释**：不只给分数，更给「哪个音没发好 + 舌头怎么放」。
"""
from __future__ import annotations

import base64
import json
from typing import Awaitable, Callable

import httpx

from .config import settings
from .tutor import L1_TIPS, score_pronunciation

# Azure 返回的音素集合（en-US）常见的汉语母语者难点 → 可执行动作
PHONEME_TIPS: dict[str, str] = {
    "TH": "舌尖轻轻放在上下齿之间送气：think 不是 sink。",
    "DH": "this / that 的 th 要振动声带，舌尖仍要露出来。",
    "R": "r 不要卷成「日」，舌尖上翘但不碰到上颚。",
    "ER": "er 是卷舌的中央元音，嘴角放松，不要读成「儿」。",
    "L": "词尾 l 舌尖要顶住上齿龈，比如 hell 不是 heo。",
    "V": "v 要上齿咬下唇，别读成 w。",
    "W": "w 是圆唇滑音，不要咬唇。",
    "Z": "z 要振动声带，像蜜蜂嗡嗡，不是 s。",
    "S": "s 不振动声带，舌尖靠近齿龈但别碰牙。",
    "NG": "词尾 -ing 的鼻音要收住，不要吞掉。",
    "N": "n 舌尖抵上齿龈，气流从鼻腔出。",
    "AE": "æ 嘴角向两边拉，嘴张得比「哎」大。",
    "EH": "e 是短促的「诶」，不要拖长。",
    "IH": "i 短促放松，不是「一」。",
    "IY": "iː 要拉长、嘴角上扬。",
    "AH": "ʌ 是短促的「啊」，嘴巴放松。",
    "T": "t 要有爆破，别吞成 d。",
    "D": "d 要振动声带，舌尖抵上齿龈。",
    "P": "p 送气要明显，别读成 b。",
    "K": "k 送气要明显，别读成 g。",
}

AZURE_MIME = {
    "audio/wav",
    "audio/x-wav",
    "audio/wave",
    "audio/ogg",
    "audio/ogg; codecs=opus",
    "audio/ogg;codecs=opus",
}


def azure_enabled() -> bool:
    return bool(getattr(settings, "azure_speech_key", "") and getattr(settings, "azure_speech_region", ""))


def provider() -> str:
    return "azure" if azure_enabled() else "text"


def _level(score: int) -> tuple[str, str]:
    if score >= 85:
        return "great", "很清晰！这就是英语母语者听到的效果。"
    if score >= 65:
        return "good", "基本能听懂。再慢一点，把词尾说完整。"
    return "try_again", "别急，我们拆成两个词，一个一个来。"


def summarize_phonemes(phonemes: list[dict], limit: int = 3) -> list[str]:
    scored = [p for p in phonemes if isinstance(p.get("score"), (int, float))]
    weakest = sorted(scored, key=lambda p: p["score"])[:limit]
    tips: list[str] = []
    for p in weakest:
        tip = PHONEME_TIPS.get(str(p.get("phoneme", "")).upper())
        if tip and tip not in tips:
            tips.append(tip)
    return tips


def parse_azure(payload: dict, target: str) -> dict | None:
    """把 Azure Pronunciation Assessment 的返回映射成本项目的统一反馈。"""
    nbest = payload.get("NBest") or []
    if not nbest:
        return None
    best = nbest[0]
    pa = best.get("PronunciationAssessment") or {}
    raw_score = pa.get("PronScore") or pa.get("AccuracyScore") or 0
    score = int(round(float(raw_score)))
    level, message = _level(score)

    words: list[dict] = []
    phonemes: list[dict] = []
    for w in best.get("Words") or []:
        wpa = w.get("PronunciationAssessment") or {}
        words.append({
            "word": w.get("Word", ""),
            "score": int(round(float(wpa.get("AccuracyScore", 0)))),
            "error": wpa.get("ErrorType", "None"),
        })
        for p in w.get("Phonemes") or []:
            ppa = p.get("PronunciationAssessment") or {}
            phonemes.append({
                "phoneme": p.get("Phoneme", ""),
                "score": int(round(float(ppa.get("AccuracyScore", 0)))),
                "word": w.get("Word", ""),
            })

    return {
        "score": score,
        "level": level,
        "message": message,
        "accuracy": pa.get("AccuracyScore"),
        "fluency": pa.get("FluencyScore"),
        "completeness": pa.get("CompletenessScore"),
        "prosody": pa.get("ProsodyScore"),
        "word_scores": words[:20],
        "phonemes": phonemes[:40],
        "tips": summarize_phonemes(phonemes) or [tip for _, tip in L1_TIPS[:1]],
        "transcript": best.get("Display") or "",
        "provider": "azure",
        "reference": target,
    }


async def _azure(
    target: str,
    audio: bytes,
    mime: str,
    post: Callable[[str, dict, bytes], Awaitable[dict]] | None = None,
) -> dict | None:
    region = getattr(settings, "azure_speech_region", "")
    key = getattr(settings, "azure_speech_key", "")
    if not region or not key:
        return None
    url = (
        f"https://{region}.stt.speech.microsoft.com/speech/recognition/"
        "conversation/cognitiveservices/v1?language=en-US"
    )
    assessment = {
        "ReferenceText": target,
        "GradingSystem": "HundredMark",
        "Granularity": "Phoneme",
        "EnableMiscue": True,
        "Dimension": "Comprehensive",
    }
    headers = {
        "Ocp-Apim-Subscription-Key": key,
        "Content-Type": mime if mime in AZURE_MIME else "audio/wav",
        "Pronunciation-Assessment": base64.b64encode(json.dumps(assessment).encode()).decode(),
        "Accept": "application/json",
    }
    try:
        if post is not None:
            payload = await post(url, headers, audio)
        else:
            async with httpx.AsyncClient(timeout=getattr(settings, "pronounce_timeout", 15)) as client:
                resp = await client.post(url, headers=headers, content=audio)
                resp.raise_for_status()
                payload = resp.json()
        return parse_azure(payload, target)
    except Exception:
        # 云端失败不是孩子的错：静默回落，由调用方决定是否提示
        return None


async def score_audio(
    target: str,
    audio: bytes,
    mime: str = "audio/wav",
    transcript: str = "",
    post: Callable[[str, dict, bytes], Awaitable[dict]] | None = None,
) -> dict:
    """音频优先，失败即文本回落。返回统一结构。"""
    if mime not in AZURE_MIME:
        # 浏览器常见的 audio/webm 不被 Azure 短音频接口接受：直接走文本，避免无谓请求
        result = score_pronunciation(target, transcript)
        result["provider"] = "text"
        result["note"] = "当前浏览器录音格式不支持音素级评测，已用文本评测代替。"
        return result

    if azure_enabled() or post is not None:
        parsed = await _azure(target, audio, mime, post=post)
        if parsed:
            return parsed

    result = score_pronunciation(target, transcript)
    result["provider"] = "text"
    result["note"] = "音素级评测暂不可用，已回落到文本评测。"
    return result


def score_text(target: str, transcript: str) -> dict:
    result = score_pronunciation(target, transcript)
    result["provider"] = "text"
    return result
