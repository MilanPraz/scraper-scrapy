"""Synchronous cache clearing, for Scrapy pipelines and Celery tasks."""
import logging

from redis import Redis

from app.redis.config import CACHE_REDIS_URL

logger = logging.getLogger(__name__)

CACHE_KEY_PATTERNS = ("products:list:*", "suggestions:list:*")


def clear_all_product_caches(redis_url: str = CACHE_REDIS_URL) -> bool:
    """Delete cached product lists and suggestions.

    Returns False instead of raising when Redis cannot be reached, so a
    finished crawl is never reported as failed because of the cache.
    """
    try:
        client = Redis.from_url(redis_url, decode_responses=True)
        try:
            for pattern in CACHE_KEY_PATTERNS:
                for key in client.scan_iter(pattern):
                    client.delete(key)
        finally:
            client.close()
        return True
    except Exception as exc:
        logger.warning("Could not clear product caches: %s", exc)
        return False
