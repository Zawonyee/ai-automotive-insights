# ruff: noqa: D107,D415
"""简单的 Redis 缓存管理器。"""

import logging
from typing import Optional

import redis.asyncio as redis

from core.config import Settings

logger = logging.getLogger(__name__)


class RedisCache:
    """简单的 Redis 缓存管理器，只提供 `get` / `set` 能力。"""

    def __init__(self):
        self.redis_client = None

    async def _connect(self) -> None:
        """连接 Redis。"""
        try:
            self.redis_client = redis.Redis(
                host=Settings.REDIS_HOST,
                port=Settings.REDIS_PORT,
                password=Settings.REDIS_PASSWORD if Settings.REDIS_PASSWORD else None,
                db=Settings.REDIS_DB,
                decode_responses=True,
            )
            await self.redis_client.ping()
            logger.info("Redis 连接成功")
        except Exception as e:
            logger.warning(f"Redis 连接失败: {e}")
            self.redis_client = None

    async def get(self, key: str) -> Optional[str]:
        """获取缓存数据。"""
        if not self.redis_client:
            await self._connect()
        if not self.redis_client:
            return None
        try:
            return await self.redis_client.get(key)
        except Exception as e:
            logger.warning(f"Redis 获取失败: {e}")
            return None

    async def set(self, key: str, value: str, ttl: int = None) -> bool:
        """设置缓存数据。"""
        if not self.redis_client:
            await self._connect()
        if not self.redis_client:
            return False
        try:
            ttl = ttl or Settings.REDIS_CACHE_TTL
            await self.redis_client.setex(key, ttl, value)
            return True
        except Exception as e:
            logger.warning(f"Redis 设置失败: {e}")
            return False


redis_cache = RedisCache()
