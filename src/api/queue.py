"""Redis Stream helpers for reliable background ingestion jobs."""

from __future__ import annotations

import os
import socket
from dataclasses import dataclass

from redis import Redis
from redis.exceptions import RedisError, ResponseError

INGESTION_QUEUE_NAME = "automotive:ingestion-jobs:stream"
INGESTION_DEAD_LETTER_QUEUE_NAME = "automotive:ingestion-jobs:dead-letter"
INGESTION_CONSUMER_GROUP = "automotive-ingestion-workers"
DEFAULT_REDIS_URL = "redis://127.0.0.1:6379/0"
DEFAULT_PENDING_IDLE_MS = 5 * 60 * 1000
DEFAULT_MAX_DELIVERY_ATTEMPTS = 3


@dataclass(frozen=True)
class IngestionQueueMessage:
    """One Redis Stream message claimed by a worker."""

    stream_id: str
    job_id: str
    delivery_attempts: int = 1
    reclaimed: bool = False


def get_redis_url() -> str:
    """Return the Redis URL used by API and worker processes."""
    return os.getenv("REDIS_URL", DEFAULT_REDIS_URL)


def get_worker_consumer_name() -> str:
    """Return a stable-ish consumer name for the current worker process."""
    return os.getenv("INGESTION_WORKER_ID") or f"{socket.gethostname()}:{os.getpid()}"


def get_redis_client() -> Redis:
    """Create a Redis client from environment configuration."""
    return Redis.from_url(get_redis_url(), decode_responses=True)


def ensure_ingestion_consumer_group(redis_client: Redis | None = None) -> None:
    """Create the ingestion consumer group if it does not exist yet."""
    client = redis_client or get_redis_client()
    try:
        client.xgroup_create(
            name=INGESTION_QUEUE_NAME,
            groupname=INGESTION_CONSUMER_GROUP,
            id="0-0",
            mkstream=True,
        )
    except ResponseError as exc:
        if "BUSYGROUP" not in str(exc):
            raise RuntimeError("Redis queue consumer group is unavailable") from exc
    except RedisError as exc:
        raise RuntimeError("Redis queue is unavailable") from exc


def enqueue_ingestion_job(job_id: str) -> None:
    """Append an ingestion job id into Redis Stream."""
    try:
        client = get_redis_client()
        ensure_ingestion_consumer_group(client)
        client.xadd(
            INGESTION_QUEUE_NAME,
            {"job_id": job_id},
            maxlen=10000,
            approximate=True,
        )
    except RedisError as exc:
        raise RuntimeError("Redis queue is unavailable") from exc


def dequeue_ingestion_message(
    *,
    timeout_seconds: int = 5,
    consumer_name: str | None = None,
    pending_idle_ms: int = DEFAULT_PENDING_IDLE_MS,
    max_delivery_attempts: int = DEFAULT_MAX_DELIVERY_ATTEMPTS,
) -> IngestionQueueMessage | None:
    """Read one new or stale pending ingestion message."""
    client = get_redis_client()
    ensure_ingestion_consumer_group(client)
    consumer = consumer_name or get_worker_consumer_name()
    try:
        result = client.xreadgroup(
            groupname=INGESTION_CONSUMER_GROUP,
            consumername=consumer,
            streams={INGESTION_QUEUE_NAME: ">"},
            count=1,
            block=timeout_seconds * 1000,
        )
    except RedisError as exc:
        raise RuntimeError("Redis queue is unavailable") from exc

    message = _parse_stream_read_result(result)
    if message is not None:
        return message

    return reclaim_stale_ingestion_message(
        consumer_name=consumer,
        pending_idle_ms=pending_idle_ms,
        max_delivery_attempts=max_delivery_attempts,
        redis_client=client,
    )


def dequeue_ingestion_job(timeout_seconds: int = 5) -> str | None:
    """Compatibility wrapper returning only the job id."""
    message = dequeue_ingestion_message(timeout_seconds=timeout_seconds)
    return message.job_id if message else None


def acknowledge_ingestion_message(stream_id: str) -> None:
    """Acknowledge a successfully handled Redis Stream message."""
    try:
        get_redis_client().xack(INGESTION_QUEUE_NAME, INGESTION_CONSUMER_GROUP, stream_id)
    except RedisError as exc:
        raise RuntimeError("Redis queue is unavailable") from exc


def reclaim_stale_ingestion_message(
    *,
    consumer_name: str | None = None,
    pending_idle_ms: int = DEFAULT_PENDING_IDLE_MS,
    max_delivery_attempts: int = DEFAULT_MAX_DELIVERY_ATTEMPTS,
    redis_client: Redis | None = None,
) -> IngestionQueueMessage | None:
    """Claim one stale pending message or dead-letter it after repeated delivery."""
    client = redis_client or get_redis_client()
    ensure_ingestion_consumer_group(client)
    consumer = consumer_name or get_worker_consumer_name()
    try:
        pending_entries = client.xpending_range(
            INGESTION_QUEUE_NAME,
            INGESTION_CONSUMER_GROUP,
            min="-",
            max="+",
            count=10,
            idle=pending_idle_ms,
        )
        for entry in pending_entries:
            stream_id = entry["message_id"]
            delivery_attempts = int(entry.get("times_delivered", 1))
            claimed_messages = client.xclaim(
                INGESTION_QUEUE_NAME,
                INGESTION_CONSUMER_GROUP,
                consumer,
                min_idle_time=pending_idle_ms,
                message_ids=[stream_id],
            )
            if not claimed_messages:
                continue
            _, fields = claimed_messages[0]
            job_id = fields.get("job_id")
            if not job_id:
                client.xack(INGESTION_QUEUE_NAME, INGESTION_CONSUMER_GROUP, stream_id)
                continue
            if delivery_attempts >= max_delivery_attempts:
                client.xadd(
                    INGESTION_DEAD_LETTER_QUEUE_NAME,
                    {
                        "job_id": job_id,
                        "original_stream_id": stream_id,
                        "reason": "max_delivery_attempts_exceeded",
                    },
                )
                client.xack(INGESTION_QUEUE_NAME, INGESTION_CONSUMER_GROUP, stream_id)
                continue
            return IngestionQueueMessage(
                stream_id=stream_id,
                job_id=job_id,
                delivery_attempts=delivery_attempts + 1,
                reclaimed=True,
            )
    except RedisError as exc:
        raise RuntimeError("Redis queue is unavailable") from exc
    return None


def _parse_stream_read_result(result: list) -> IngestionQueueMessage | None:
    """Parse redis-py xreadgroup output into a queue message."""
    if not result:
        return None
    _, messages = result[0]
    if not messages:
        return None
    stream_id, fields = messages[0]
    job_id = fields.get("job_id")
    if not job_id:
        acknowledge_ingestion_message(stream_id)
        return None
    return IngestionQueueMessage(stream_id=stream_id, job_id=job_id)
