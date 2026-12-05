"""SQLite 持久层：表结构 + 轻量查询助手。

生产环境请替换为 PostgreSQL（schema 与仓储函数接口保持不变即可），
本项目用 SQLite 是为了「一条命令跑起来」，让评审能直接体验闭环。
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from typing import Any, Iterable

from .config import settings

SCHEMA = """
PRAGMA journal_mode=WAL;

CREATE TABLE IF NOT EXISTS families (
  id          TEXT PRIMARY KEY,
  code        TEXT NOT NULL UNIQUE,
  pin_hash    TEXT NOT NULL,
  plan        TEXT NOT NULL DEFAULT 'free',
  created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS children (
  id           TEXT PRIMARY KEY,
  family_id    TEXT NOT NULL REFERENCES families(id),
  name         TEXT NOT NULL,
  age          INTEGER NOT NULL,
  level_id     TEXT NOT NULL,
  daily_goal   INTEGER NOT NULL DEFAULT 10,   -- 每日最低分钟数（"地板值"）
  avatar       TEXT NOT NULL DEFAULT 'sprout',
  consent_at   TEXT,                          -- 监护人同意的记录时间（儿童隐私合规）
  created_at   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_children_family ON children(family_id);

CREATE TABLE IF NOT EXISTS child_state (
  child_id         TEXT PRIMARY KEY REFERENCES children(id),
  xp               INTEGER NOT NULL DEFAULT 0,
  coins            INTEGER NOT NULL DEFAULT 0,
  streak_current   INTEGER NOT NULL DEFAULT 0,
  streak_best      INTEGER NOT NULL DEFAULT 0,
  freezes          INTEGER NOT NULL DEFAULT 1,
  last_goal_date   TEXT,
  last_active_date TEXT,
  garden_points    INTEGER NOT NULL DEFAULT 0,
  total_minutes    REAL NOT NULL DEFAULT 0,
  updated_at       TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS item_state (
  child_id   TEXT NOT NULL,
  item_id    TEXT NOT NULL,
  stability  REAL NOT NULL DEFAULT 0,
  difficulty REAL NOT NULL DEFAULT 5,
  reps       INTEGER NOT NULL DEFAULT 0,
  lapses     INTEGER NOT NULL DEFAULT 0,
  due_at     TEXT,
  last_grade INTEGER,
  updated_at TEXT NOT NULL,
  PRIMARY KEY (child_id, item_id)
);
CREATE INDEX IF NOT EXISTS idx_item_due ON item_state(child_id, due_at);

CREATE TABLE IF NOT EXISTS sessions (
  id           TEXT PRIMARY KEY,
  child_id     TEXT NOT NULL,
  level_id     TEXT NOT NULL,
  kind         TEXT NOT NULL,             -- lesson | review | story | free
  status       TEXT NOT NULL,             -- active | completed
  plan_json    TEXT NOT NULL,
  started_at   TEXT NOT NULL,
  completed_at TEXT,
  minutes      REAL NOT NULL DEFAULT 0,
  xp           INTEGER NOT NULL DEFAULT 0,
  correct      INTEGER NOT NULL DEFAULT 0,
  answered     INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_sessions_child ON sessions(child_id, started_at);

CREATE TABLE IF NOT EXISTS practice_events (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  child_id   TEXT NOT NULL,
  session_id TEXT NOT NULL,
  item_id    TEXT NOT NULL,
  skill      TEXT NOT NULL,
  correct    INTEGER NOT NULL,
  grade      INTEGER NOT NULL,
  latency_ms INTEGER,
  hint_used  INTEGER NOT NULL DEFAULT 0,
  is_review  INTEGER NOT NULL DEFAULT 0,
  step_id    TEXT,
  client_event_id TEXT,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_events_child ON practice_events(child_id, created_at);
-- 幂等唯一索引在 init_db() 里创建：旧库要先补 client_event_id 列，否则这里会报 no such column

CREATE TABLE IF NOT EXISTS badges (
  child_id  TEXT NOT NULL,
  badge_id  TEXT NOT NULL,
  earned_at TEXT NOT NULL,
  PRIMARY KEY (child_id, badge_id)
);

CREATE TABLE IF NOT EXISTS intentions (
  child_id    TEXT PRIMARY KEY,
  cue         TEXT NOT NULL,
  time_of_day TEXT NOT NULL,
  days_json   TEXT NOT NULL,
  created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS reader_events (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  child_id   TEXT NOT NULL,
  unit_id    TEXT NOT NULL,
  day        TEXT NOT NULL,
  correct    INTEGER NOT NULL,
  created_at TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_reader_day ON reader_events(child_id, unit_id, day);

CREATE TABLE IF NOT EXISTS speech_samples (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  child_id      TEXT NOT NULL,
  item_id       TEXT,
  score         INTEGER NOT NULL,
  phonemes_json TEXT NOT NULL DEFAULT '[]',
  created_at    TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_speech_child ON speech_samples(child_id, created_at);

CREATE TABLE IF NOT EXISTS chat_messages (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  child_id   TEXT NOT NULL,
  role       TEXT NOT NULL,
  content    TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS story_events (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  child_id   TEXT NOT NULL,
  story_id   TEXT NOT NULL,
  day        TEXT NOT NULL,
  correct    INTEGER NOT NULL,
  created_at TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_story_day ON story_events(child_id, story_id, day);

CREATE TABLE IF NOT EXISTS app_config (
  key        TEXT PRIMARY KEY,
  value      TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS redeem_codes (
  code       TEXT PRIMARY KEY,
  plan       TEXT NOT NULL,
  days       INTEGER NOT NULL,
  note       TEXT NOT NULL DEFAULT '',
  used_by    TEXT,
  used_at    TEXT,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS stories (
  id         TEXT PRIMARY KEY,
  child_id   TEXT NOT NULL,
  theme      TEXT NOT NULL,
  level_id   TEXT NOT NULL,
  content    TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS subscriptions (
  id           TEXT PRIMARY KEY,
  family_id    TEXT NOT NULL REFERENCES families(id),
  plan         TEXT NOT NULL,                -- plus | family
  cycle        TEXT NOT NULL,                -- month | year
  amount_cents INTEGER NOT NULL DEFAULT 0,
  provider     TEXT NOT NULL DEFAULT 'sandbox',
  status       TEXT NOT NULL DEFAULT 'active', -- active | canceled | expired
  started_at   TEXT NOT NULL,
  expires_at   TEXT NOT NULL,
  created_at   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sub_family ON subscriptions(family_id, created_at);

CREATE TABLE IF NOT EXISTS reports (
  child_id   TEXT NOT NULL,
  week       TEXT NOT NULL,
  payload    TEXT NOT NULL,
  created_at TEXT NOT NULL,
  PRIMARY KEY (child_id, week)
);
"""


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(settings.db_path, check_same_thread=False, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


@contextmanager
def tx():
    conn = connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _ensure_columns(conn: sqlite3.Connection, table: str, columns: dict[str, str]) -> None:
    """轻量迁移：SQLite 无法为已存在的表自动加列，这里按需 ALTER。"""
    existing = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
    for name, ddl in columns.items():
        if name not in existing:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}")


def init_db() -> None:
    with tx() as conn:
        conn.executescript(SCHEMA)
        # 兼容旧库：离线重放与复习步骤需要的列
        _ensure_columns(conn, "children", {"consent_at": "TEXT"})
        _ensure_columns(conn, "families", {"plan_expires_at": "TEXT"})
        _ensure_columns(conn, "practice_events", {
            "is_review": "INTEGER NOT NULL DEFAULT 0",
            "step_id": "TEXT",
            "client_event_id": "TEXT",
        })
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_events_idempotent"
            " ON practice_events(session_id, client_event_id) WHERE client_event_id IS NOT NULL"
        )


def q(conn: sqlite3.Connection, sql: str, params: Iterable[Any] = ()) -> list[dict]:
    return [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]


def q1(conn: sqlite3.Connection, sql: str, params: Iterable[Any] = ()) -> dict | None:
    row = conn.execute(sql, tuple(params)).fetchone()
    return dict(row) if row else None


def execute(conn: sqlite3.Connection, sql: str, params: Iterable[Any] = ()) -> None:
    conn.execute(sql, tuple(params))
