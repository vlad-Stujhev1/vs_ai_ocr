from celery import Celery

# Создаем экземпляр Celery
celery = Celery(
    'ocr_tasks',
    broker='redis://localhost:6379/0',
    backend='redis://localhost:6379/0',
    include=['ocr_app']  # Указываем основной файл
)

# Настройки Celery
celery.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    task_track_started=True,
    task_time_limit=300,  # 5 минут на задачу
)
