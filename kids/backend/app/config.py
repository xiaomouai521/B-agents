"""星芽英语 · 运行时配置。

设计原则：
- 默认零密钥可运行（离线 AI 导师 + 本地 SQLite），方便评审与演示；
- 配置真实 LLM 后自动切换到在线导师，接口契约不变；
- 儿童产品默认最小化采集：不落库自由文本聊天以外的任何个人身份信息。
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent          # kids/backend
KIDS_DIR = BASE_DIR.parent                                  # kids
SEED_DIR = BASE_DIR / "seed"
H5_DIR = KIDS_DIR / "h5"
ADMIN_DIR = KIDS_DIR / "admin"
DATA_DIR = Path(os.getenv("STARSPROUT_DATA_DIR", BASE_DIR / "data"))


@dataclass(frozen=True)
class Settings:
    app_name: str = "StarSprout Kids English API"
    api_prefix: str = "/api/v1"
    secret: str = os.getenv("STARSPROUT_SECRET", "dev-only-secret-change-me")
    token_ttl_seconds: int = int(os.getenv("STARSPROUT_TOKEN_TTL", 60 * 60 * 12))

    db_path: Path = field(default_factory=lambda: DATA_DIR / "starsproud.db")
    seed_path: Path = field(default_factory=lambda: SEED_DIR / "curriculum.json")

    # LLM：任何 OpenAI 兼容网关 / Anthropic 兼容网关均可，留空则使用离线导师引擎
    llm_base_url: str = os.getenv("STARSPROUT_LLM_BASE_URL", "")
    llm_api_key: str = os.getenv("STARSPROUT_LLM_API_KEY", "")
    llm_model: str = os.getenv("STARSPROUT_LLM_MODEL", "gpt-4o-mini")
    llm_timeout: float = float(os.getenv("STARSPROUT_LLM_TIMEOUT", "20"))

    # 发音评测：配置 Azure Speech 后启用音素级评测，否则使用文本级
    azure_speech_key: str = os.getenv("STARSPROUT_AZURE_SPEECH_KEY", "")
    azure_speech_region: str = os.getenv("STARSPROUT_AZURE_SPEECH_REGION", "")
    pronounce_timeout: float = float(os.getenv("STARSPROUT_PRONOUNCE_TIMEOUT", "15"))
    max_pronounce_bytes: int = int(os.getenv("STARSPROUT_MAX_PRONOUNCE_BYTES", str(2_000_000)))

    # 产品护栏
    max_daily_minutes: int = int(os.getenv("STARSPROUT_MAX_DAILY_MINUTES", "30"))
    # 对话/故事/档案的日配额已改由 app/billing.py 按套餐给出（免费的 20 轮
    # 与「不无限陪伴」的定位相矛盾，也会烧掉评测用的 token 预算）。
    # 运营后台密码：只用于换取 admin 令牌，不参与任何业务逻辑
    admin_password: str = os.getenv("STARSPROUT_ADMIN_PASSWORD", "starsprout-admin")

    rate_limit_enabled: bool = os.getenv("STARSPROUT_RATELIMIT", "1").lower() not in ("0", "false", "off", "no")
    # 单节课内同一题目的最大作答次数（防止刷 XP，同时允许一次改错机会）
    max_attempts_per_item: int = int(os.getenv("STARSPROUT_MAX_ATTEMPTS", "2"))


settings = Settings()
DATA_DIR.mkdir(parents=True, exist_ok=True)
