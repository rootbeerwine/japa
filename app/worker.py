from app.queue import redis_conn


if __name__ == "__main__":
    if redis_conn is None:
        raise RuntimeError("Redis worker cannot start while QUEUE_MODE=inline or REDIS_URL is empty")

    from rq import Worker

    worker = Worker(["accrual"], connection=redis_conn)
    worker.work()
