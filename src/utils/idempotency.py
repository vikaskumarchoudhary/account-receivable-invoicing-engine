from redis import Redis
import json
from typing import Optional, Any
from datetime import timedelta
import os


class IdempotencyHandler:
    """Handles idempotent operations using Redis"""

    def __init__(self):
        redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
        self.redis = Redis.from_url(redis_url, decode_responses=True)
        self.ttl_seconds = 86400  # 24 hours

    def get_cached_response(self, idempotency_key: str) -> Optional[dict]:
        """Retrieve cached response for idempotency key"""

        if not idempotency_key:
            return None

        key = f"idempotent:{idempotency_key}"
        cached = self.redis.get(key)

        if cached:
            return json.loads(cached)

        return None

    def cache_response(
            self,
            idempotency_key: str,
            response_data: dict,
            status_code: int = 201
    ) -> None:
        """Cache response for idempotency key"""

        if not idempotency_key:
            return

        key = f"idempotent:{idempotency_key}"
        data = {
            "response": response_data,
            "status_code": status_code,
            "timestamp": str(datetime.utcnow())
        }

        self.redis.setex(
            key,
            self.ttl_seconds,
            json.dumps(data)
        )

    def is_duplicate(self, idempotency_key: str) -> bool:
        """Check if request with this key has been processed"""

        if not idempotency_key:
            return False

        key = f"idempotent:{idempotency_key}"
        return self.redis.exists(key) > 0

    def clear_cache(self, idempotency_key: str) -> None:
        """Clear cached response for idempotency key"""

        if idempotency_key:
            key = f"idempotent:{idempotency_key}"
            self.redis.delete(key)