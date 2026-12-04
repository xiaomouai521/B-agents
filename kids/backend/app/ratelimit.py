"""进程内限流（令牌桶的简化滑窗）。

生产应替换为 Redis + 分布式计数；这里保留零依赖实现，保证演示与单机部署可用。
设计要点：
- 按「作用域 + 身份」分桶，登录按 IP、作答按孩子，互不干扰；
- 拒绝时返回 Retry-After，客户端可以温和提示而不是直接报错；
- 桶数量有上限，避免被随机 key 打爆内存。
"""
from __future__ import annotations

import threading
import time
from collections import deque

from fastapi import HTTPException

_buckets: dict[str, deque[float]] = {}
_lock = threading.Lock()
_MAX_BUCKETS = 5000


def check(key: str, limit: int, window_seconds: int, enabled: bool = True) -> None:
    """超过 limit 次 / window 秒则抛 429。"""
    if not enabled or limit <= 0:
        return
    now = time.monotonic()
    with _lock:
        if len(_buckets) > _MAX_BUCKETS:
            for k in [k for k, v in _buckets.items() if not v][:1000]:
                _buckets.pop(k, None)
        bucket = _buckets.setdefault(key, deque())
        while bucket and now - bucket[0] > window_seconds:
            bucket.popleft()
        if len(bucket) >= limit:
            retry_after = max(1, int(window_seconds - (now - bucket[0])) + 1)
            raise HTTPException(
                status_code=429,
                detail=f"慢一点点，{retry_after} 秒后再试",
                headers={"Retry-After": str(retry_after)},
            )
        bucket.append(now)


def reset() -> None:
    """仅供测试使用。"""
    with _lock:
        _buckets.clear()
