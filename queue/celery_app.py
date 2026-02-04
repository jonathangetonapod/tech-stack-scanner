"""
Celery application configuration
"""
from celery import Celery
from config import get_settings

settings = get_settings()

# Create Celery app
celery_app = Celery(
    'tech_scanner',
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=['queue.tasks']
)

# Configure Celery
celery_app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,

    # Performance tuning
    worker_concurrency=settings.celery_worker_concurrency,
    worker_prefetch_multiplier=settings.celery_worker_prefetch_multiplier,
    worker_max_tasks_per_child=settings.celery_max_tasks_per_child,

    # Task execution
    task_acks_late=True,  # Acknowledge after task completes (fault tolerance)
    task_reject_on_worker_lost=True,
    task_time_limit=60,  # Hard timeout: 60 seconds
    task_soft_time_limit=50,  # Soft timeout: 50 seconds

    # Retry configuration
    task_autoretry_for=(Exception,),
    task_retry_kwargs={'max_retries': 3, 'countdown': 60},

    # Rate limiting (optional)
    # task_default_rate_limit='100/m',  # Max 100 tasks per minute globally

    # Result backend settings
    result_expires=3600,  # Results expire after 1 hour
    result_extended=True,
)

if __name__ == '__main__':
    celery_app.start()
