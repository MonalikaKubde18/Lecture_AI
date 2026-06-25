import logging
import threading
from collections import defaultdict

logger = logging.getLogger(__name__)

subscribers = defaultdict(list)
subscribers_lock = threading.Lock()


def add_subscriber(job_id, queue):
    with subscribers_lock:
        subscribers[job_id].append(queue)


def remove_subscriber(job_id, queue):
    with subscribers_lock:
        if job_id in subscribers and queue in subscribers[job_id]:
            subscribers[job_id].remove(queue)
            if not subscribers[job_id]:
                del subscribers[job_id]


def publish_update(job_id, event_type, payload):
    with subscribers_lock:
        queues = list(subscribers.get(job_id, []))

    for queue in queues:
        try:
            queue.put((event_type, payload))
        except Exception:
            logger.exception("Failed to publish SSE event for job %s", job_id)
