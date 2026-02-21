from app.queue import InlineQueue


def _sample_job(a: int, b: int) -> int:
    return a + b


def test_inline_queue_executes_job_path_immediately():
    queue = InlineQueue()
    result = queue.enqueue("tests.test_queue._sample_job", 2, 3)
    assert result == 5
