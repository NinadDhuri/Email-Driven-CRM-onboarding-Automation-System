from fastapi import HTTPException, Request
from redis import Redis

from app.core.config import get_settings


redis_client = Redis.from_url(get_settings().redis_url, decode_responses=True)


def check_rate_limit(request: Request) -> None:
    client_ip = request.client.host if request.client else "unknown"
    settings = get_settings()
    key = f"ratelimit:{client_ip}"
    count = redis_client.incr(key)
    if count == 1:
        redis_client.expire(key, 60)
    if count > settings.rate_limit_per_minute:
        raise HTTPException(status_code=429, detail="Rate limit exceeded")
