---
Высокопроизводительный OCR API для обработки изображений и PDF документов
---

# 🚀 VS_AI OCR API

![Python](https://img.shields.io/badge/Python-3.12+-blue.svg)
![Flask](https://img.shields.io/badge/Flask-2.3-green.svg)
![Celery](https://img.shields.io/badge/Celery-5.3-yellow.svg)
![Redis](https://img.shields.io/badge/Redis-7.0-red.svg)
![License](https://img.shields.io/badge/License-MIT-orange.svg)

Высокопроизводительный OCR API для обработки изображений и PDF документов с использованием Flask, Celery и Tesseract.

## ✨ Возможности

- 📸 **Распознавание текста** с изображений (JPG, PNG, etc.)
- 📄 **Асинхронная обработка PDF** через Celery workers
- 🚀 **Redis очередь** для фоновых задач
- 🛡️ **Защита от DDoS** через Nginx и Cloudflare
- 📊 **Мониторинг задач** в реальном времени
- 🌐 **RESTful API** с документацией
- 🔧 **Простое развертывание** через systemd


## 📦 Установка

### Системные зависимости
```bash
# Ubuntu/Debian
sudo apt update
sudo apt install -y tesseract-ocr tesseract-ocr-rus tesseract-ocr-eng \
    poppler-utils redis-server libmagic1 python3-venv

Клонирование репозитория

```bash
git clone https://github.com/yourusername/vs_ai.git
cd vs_ai
--------------------------------------------
Виртуальное окружение и зависимости
--------------------------------------------
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

--------------------------------------------
Конфигурация
--------------------------------------------
Environment variables

bash
cp .env.example .env
nano .env

ini
FLASK_ENV=production
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/0
TESSERACT_CMD=/usr/bin/tesseract

--------------------------------------------
Systemd services
--------------------------------------------
bash
# Копируем конфиги
sudo cp config/ocr_app.service /etc/systemd/system/
sudo cp config/celery_ocr.service /etc/systemd/system/

# Перезагружаем systemd
sudo systemctl daemon-reload

--------------------------------------------
🚀 Запуск
--------------------------------------------
Development mode
bash
# Flask application
source .venv/bin/activate
python app/ocr_app.py

# Celery worker
celery -A app.ocr_app.celery worker --loglevel=info

--------------------------------------------
Production mode
--------------------------------------------
bash
# Запуск сервисов
sudo systemctl start redis-server
sudo systemctl start ocr_app.service
sudo systemctl start celery_ocr.service

# Автозагрузка
sudo systemctl enable ocr_app.service celery_ocr.service

--------------------------------------------
📡 API Endpoints
🖼️ Обработка изображений
--------------------------------------------
http
POST /ocr
Content-Type: multipart/form-data

Body:
- image: файл изображения
- language: язык (по умолчанию: rus+eng)

--------------------------------------------
📄 Обработка PDF
--------------------------------------------
http
POST /ocr/pdf
Content-Type: multipart/form-data

Body:
- file: PDF файл
- language: язык (по умолчанию: rus+eng)


--------------------------------------------
📊 Статус задачи
--------------------------------------------
http
GET /ocr/task/{task_id}
🩺 Health check
http
GET /health_check

--------------------------------------------
# 🛡️ Защита от DDoS
--------------------------------------------
Проект включает многоуровневую защиту:

- **Cloudflare** - WAF, Rate limiting, DDoS protection
- **Nginx** - ограничение запросов, таймауты
- **Celery** - асинхронная обработка
- **Redis** - кэширование и очереди

--------------------------------------------
## 📊 Мониторинг
--------------------------------------------
```bash
# Логи Flask
sudo journalctl -u ocr_app.service -f

# Логи Celery
sudo journalctl -u celery_ocr.service -f

# Статус очереди
curl http://localhost:8080/ocr/queue/status


--------------------------------------------
vs_ai/
├── app/
│   ├── ocr_app.py          # Основное Flask приложение
│   ├── celery_config.py    # Конфигурация Celery
│   ├── __init__.py         # Инициализация пакета
│   └── templates/          # HTML шаблоны
├── config/
│   ├── ocr_app.service     # Systemd service
│   └── celery_ocr.service  # Celery service
├── data/                   # Данные приложения
├── logs/                   # Логи
├── requirements.txt        # Зависимости Python
└── README.md              # Документация
--------------------------------------------

Добавление новой функциональности
Создайте feature branch

Реализуйте изменения
Добавьте тесты
Создайте Pull Request
----------------------------------------------------------------------------------
📝 Лицензия
Этот проект распространяется под лицензией MIT. См. файл LICENSE для подробностей.
----------------------------------------------------------------------------------
👥 Авторы
vs_ai
--------------------------------------------
⭐ Поддержка
Если вам нравится проект, поставьте звезду на GitHub!
Примечание: Для production использования рекомендуется:
Использовать Gunicorn вместо development сервера Flask
Настроить мониторинг через Prometheus/Grafana
Реализовать полноценную аутентификацию API
Настроить резервное копирование данных
