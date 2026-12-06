"""运行时配置（运营后台可改，落 SQLite 的 app_config 表）。

原则：
- **密钥只来自环境变量**（`STARSPROUT_LLM_API_KEY`），后台永远看不到也写不了 key；
  后台能改的是模型、base_url、开关、生成长度这类"调参"项。
- 读取统一走 `get(key)`，没配置就回落到环境变量默认值，避免两套真相。
"""
from __future__ import annotations

from datetime import datetime, timezone

from .config import settings
from .db import q, tx

# 后台可见的键：键 -> (中文名, 说明, 是否密钥)
FIELDS = {
    "llm_enabled": ("启用在线大模型", "关闭后所有 AI 能力回落到离线引擎", False),
    "llm_base_url": ("模型 Base URL", "OpenAI 兼容接口，例如 https://api.deepseek.com/v1", False),
    "llm_model": ("模型名称", "例如 deepseek-chat / qwen-plus / gpt-4o-mini", False),
    "llm_timeout": ("超时（秒）", "超过即回落到离线引擎", False),
    "story_max_words": ("故事长度上限（词）", "越长越贵，3-5 岁建议 60，9-12 岁 200", False),
    "chat_daily_note": ("对话页提示语", "家长可见的一句话，可留空", False),
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def defaults() -> dict[str, str]:
    return {
        "llm_enabled": "1" if settings.llm_api_key else "0",
        "llm_base_url": settings.llm_base_url,
        "llm_model": settings.llm_model,
        "llm_timeout": str(settings.llm_timeout),
        "story_max_words": "140",
        "chat_daily_note": "",
    }


def get_all() -> dict[str, str]:
    merged = defaults()
    try:
        with tx() as conn:
            for row in q(conn, "SELECT key, value FROM app_config"):
                if row["key"] in FIELDS:
                    merged[row["key"]] = row["value"]
    except Exception:  # noqa: BLE001 - 表还没建好时用默认值，别让健康检查挂掉
        return merged
    return merged


def get(key: str, fallback: str | None = None) -> str:
    return get_all().get(key, fallback if fallback is not None else "")


def set_many(values: dict[str, str]) -> dict[str, str]:
    clean = {k: str(v) for k, v in values.items() if k in FIELDS}
    with tx() as conn:
        for k, v in clean.items():
            conn.execute(
                "INSERT INTO app_config(key, value, updated_at) VALUES (?,?,?)"
                " ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
                (k, v, _now()),
            )
    return get_all()


def llm_status() -> dict:
    """给后台/健康检查用：到底能不能调用真模型。"""
    cfg = get_all()
    enabled = cfg["llm_enabled"] == "1"
    has_key = bool(settings.llm_api_key)
    return {
        "enabled": enabled,
        "configured": enabled and has_key and bool(cfg["llm_base_url"]),
        "has_key": has_key,
        "key_hint": (settings.llm_api_key[:4] + "…" + settings.llm_api_key[-4:]) if has_key and len(settings.llm_api_key) > 8 else "",
        "base_url": cfg["llm_base_url"],
        "model": cfg["llm_model"],
        "timeout": cfg["llm_timeout"],
        "story_max_words": cfg["story_max_words"],
        "effective_engine": "online" if (enabled and has_key) else "offline",
    }
