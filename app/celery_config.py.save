from celery import Celery

# Создаем Celery instance
celery = Celery(
    'app.ocr_app',
    broker='redis://localhost:6379/0',
    backend='redis://localhost:6379/0',
    include=['app.ocr_app']  # Автоматическое обнаружение задач
)

