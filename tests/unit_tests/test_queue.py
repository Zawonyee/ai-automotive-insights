from __future__ import annotations

from api import queue


class FakeRedis:
    def __init__(self) -> None:
        self.groups: list[tuple[str, str]] = []
        self.streams: dict[str, list[tuple[str, dict[str, str]]]] = {}
        self.acked: list[tuple[str, str, str]] = []
        self.pending_entries: list[dict[str, object]] = []
        self.claimed_messages: list[tuple[str, dict[str, str]]] = []

    def xgroup_create(self, *, name: str, groupname: str, id: str, mkstream: bool) -> None:
        self.groups.append((name, groupname))
        if mkstream:
            self.streams.setdefault(name, [])

    def xadd(
        self,
        name: str,
        fields: dict[str, str],
        maxlen: int | None = None,
        approximate: bool | None = None,
    ) -> str:
        stream_id = f"{len(self.streams.setdefault(name, [])) + 1}-0"
        self.streams[name].append((stream_id, fields))
        return stream_id

    def xreadgroup(
        self,
        *,
        groupname: str,
        consumername: str,
        streams: dict[str, str],
        count: int,
        block: int,
    ) -> list:
        stream_name = next(iter(streams))
        messages = self.streams.get(stream_name, [])
        return [(stream_name, messages[:count])] if messages else []

    def xack(self, name: str, groupname: str, stream_id: str) -> int:
        self.acked.append((name, groupname, stream_id))
        return 1

    def xpending_range(
        self,
        name: str,
        groupname: str,
        min: str,
        max: str,
        count: int,
        idle: int,
    ) -> list[dict[str, object]]:
        return self.pending_entries[:count]

    def xclaim(
        self,
        name: str,
        groupname: str,
        consumername: str,
        min_idle_time: int,
        message_ids: list[str],
    ) -> list[tuple[str, dict[str, str]]]:
        return [message for message in self.claimed_messages if message[0] in message_ids]


def test_enqueue_ingestion_job_uses_redis_stream(monkeypatch) -> None:
    fake = FakeRedis()
    monkeypatch.setattr(queue, "get_redis_client", lambda: fake)

    queue.enqueue_ingestion_job("job-1")

    assert fake.groups == [(queue.INGESTION_QUEUE_NAME, queue.INGESTION_CONSUMER_GROUP)]
    assert fake.streams[queue.INGESTION_QUEUE_NAME][0][1] == {"job_id": "job-1"}


def test_dequeue_ingestion_message_reads_stream_message(monkeypatch) -> None:
    fake = FakeRedis()
    fake.streams[queue.INGESTION_QUEUE_NAME] = [("1-0", {"job_id": "job-1"})]
    monkeypatch.setattr(queue, "get_redis_client", lambda: fake)

    message = queue.dequeue_ingestion_message(timeout_seconds=0, consumer_name="worker-a")

    assert message is not None
    assert message.stream_id == "1-0"
    assert message.job_id == "job-1"
    assert message.reclaimed is False


def test_reclaim_stale_ingestion_message_claims_pending_message() -> None:
    fake = FakeRedis()
    fake.pending_entries = [{"message_id": "2-0", "times_delivered": 1}]
    fake.claimed_messages = [("2-0", {"job_id": "job-2"})]

    message = queue.reclaim_stale_ingestion_message(
        consumer_name="worker-b",
        pending_idle_ms=1000,
        redis_client=fake,
    )

    assert message is not None
    assert message.stream_id == "2-0"
    assert message.job_id == "job-2"
    assert message.delivery_attempts == 2
    assert message.reclaimed is True


def test_reclaim_stale_ingestion_message_dead_letters_after_max_attempts() -> None:
    fake = FakeRedis()
    fake.pending_entries = [{"message_id": "3-0", "times_delivered": 3}]
    fake.claimed_messages = [("3-0", {"job_id": "job-3"})]

    message = queue.reclaim_stale_ingestion_message(
        consumer_name="worker-c",
        pending_idle_ms=1000,
        max_delivery_attempts=3,
        redis_client=fake,
    )

    assert message is None
    assert fake.streams[queue.INGESTION_DEAD_LETTER_QUEUE_NAME][0][1]["job_id"] == "job-3"
    assert fake.acked == [(queue.INGESTION_QUEUE_NAME, queue.INGESTION_CONSUMER_GROUP, "3-0")]
