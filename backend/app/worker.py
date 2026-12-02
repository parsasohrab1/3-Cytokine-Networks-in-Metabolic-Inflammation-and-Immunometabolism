"""Celery entrypoint for the validation queue.

The API defaults to IMN_QUEUE=inline and writes a finished job row in the same
request. Operators who set IMN_QUEUE=celery and a Redis broker can run:

    celery -A app.worker.celery_app worker --loglevel=info
"""

from __future__ import annotations

from app.config import load_settings
from app.network.fit import score_fit
from app.network.validator import validate

settings = load_settings()
celery_app = None

if settings.redis_url and settings.imn_queue == "celery":
    from celery import Celery

    celery_app = Celery("immunomet", broker=settings.redis_url, backend=settings.redis_url)
    celery_app.conf.update(task_ignore_result=False, task_serializer="json", accept_content=["json"])


def screen(payload: dict) -> dict:
    validation = validate(payload)
    fit = score_fit(payload)
    return {"validation": validation, "fit": fit}


if celery_app is not None:

    @celery_app.task(name="immunomet.validate")
    def validate_task(payload: dict) -> dict:
        return screen(payload)
