# -*- coding: utf-8 -*-
import os
import io
import logging
import time
import base64
import json
import magic
from logging.handlers import RotatingFileHandler
from flask import Flask, request, jsonify, render_template
import numpy as np
from PIL import Image
import pytesseract
from pdf2image import convert_from_bytes
from PyPDF2 import PdfReader
from celery import current_task
from celery.result import AsyncResult
from app.celery_config import celery  # ÐÐ´Ð¸Ð½ÑÐ¹ ÑÐºÐ·ÐµÐ¼Ð¿Ð»ÑÑ Celery

# ÐÑÑÑ Ðº tesseract
pytesseract.pytesseract.tesseract_cmd = r"/usr/bin/tesseract"

app = Flask(__name__)

# ========================
# ÐÐÐÐÐ ÐÐÐÐÐÐ
# ========================
log_dir = os.path.join(os.path.dirname(__file__), "logs")
os.makedirs(log_dir, exist_ok=True)

log_handler = RotatingFileHandler(
    os.path.join(log_dir, "ocr_api.log"),
    maxBytes=10*1024*1024,
    backupCount=5
)
log_handler.setFormatter(logging.Formatter(
    '[%(asctime)s] %(levelname)s in %(module)s: %(message)s'
))
app.logger.addHandler(log_handler)
app.logger.setLevel(logging.INFO)

# ========================
# ÐÐÐÐÐÐÐ¡ÐÐÐ¯ Ð¡ÐÐ ÐÐÐÐÐÐÐ¦ÐÐ¯
# ========================
def safe_serialize(obj):
    if isinstance(obj, (int, float, str, bool, type(None))):
        return obj
    elif isinstance(obj, dict):
        return {k: safe_serialize(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [safe_serialize(i) for i in obj]
    elif isinstance(obj, tuple):
        return tuple(safe_serialize(i) for i in obj)
    elif hasattr(obj, '__dict__'):
        return safe_serialize(obj.__dict__)
    else:
        try:
            return str(obj)
        except Exception:
            return "[Unserializable object]"

# ========================
# CELERY TASKS (ÐÐ¡ÐÐÐ¥Ð ÐÐÐÐÐ¯ ÐÐÐ ÐÐÐÐ¢ÐÐ)
# ========================
@celery.task(bind=True, max_retries=3)
def process_pdf_page_task(self, pdf_data, page_num, language='rus+eng'):
    """ÐÐ±ÑÐ°Ð±Ð¾ÑÐºÐ° Ð¾Ð´Ð½Ð¾Ð¹ ÑÑÑÐ°Ð½Ð¸ÑÑ PDF Ð² ÑÐ¾Ð½Ð¾Ð²Ð¾Ð¼ ÑÐµÐ¶Ð¸Ð¼Ðµ"""
    try:
        app.logger.info(f"Processing PDF page {page_num}, task: {current_task.request.id}")
        
        images = convert_from_bytes(
            pdf_data, 
            first_page=page_num, 
            last_page=page_num,
            dpi=300,
            thread_count=2
        )
        
        if not images:
            return {"error": f"Page {page_num} not found", "status": "failed"}
        
        image = images[0]
        
        if image.mode != 'RGB':
            image = image.convert('RGB')
        
        custom_config = r'--oem 1 --psm 3'
        text = pytesseract.image_to_string(image, lang=language, config=custom_config)
        
        result = {
            "page": page_num,
            "text": text.strip(),
            "status": "success",
            "task_id": current_task.request.id
        }
        
        app.logger.info(f"Successfully processed PDF page {page_num}")
        return result
        
    except Exception as e:
        app.logger.error(f"Error processing PDF page {page_num}: {str(e)}")
        self.retry(exc=e, countdown=30)

@celery.task
def process_entire_pdf_task(pdf_data, language='rus+eng'):
    """ÐÐ±ÑÐ°Ð±Ð¾ÑÐºÐ° Ð²ÑÐµÐ³Ð¾ PDF ÑÐ°Ð¹Ð»Ð° (ÑÐ¾Ð·Ð´Ð°ÐµÑ Ð·Ð°Ð´Ð°ÑÐ¸ Ð´Ð»Ñ ÐºÐ°Ð¶Ð´Ð¾Ð¹ ÑÑÑÐ°Ð½Ð¸ÑÑ)"""
    try:
        app.logger.info(f"Starting PDF processing task")
        
        pdf_file = io.BytesIO(pdf_data)
        reader = PdfReader(pdf_file)
        total_pages = len(reader.pages)
        
        app.logger.info(f"PDF has {total_pages} pages")
        
        tasks = []
        for page_num in range(1, total_pages + 1):
            task = process_pdf_page_task.delay(pdf_data, page_num, language)
            tasks.append({
                "page": page_num,
                "task_id": task.id
            })
        
        return {
            "task_id": current_task.request.id,
            "total_pages": total_pages,
            "status": "processing",
            "page_tasks": tasks,
            "message": f"PDF processing started for {total_pages} pages"
        }
        
    except Exception as e:
        app.logger.error(f"Error in PDF processing task: {str(e)}")
        return {"error": str(e), "status": "failed"}

# ========================
# Ð­ÐÐÐÐÐÐÐ¢Ð« API
# ========================

@app.route('/ocr', methods=['POST'])
def ocr():
    """ÐÐ±ÑÐ°Ð±Ð¾ÑÐºÐ° Ð¾Ð´Ð¸Ð½Ð¾ÑÐ½Ð¾Ð³Ð¾ Ð¸Ð·Ð¾Ð±ÑÐ°Ð¶ÐµÐ½Ð¸Ñ Ð¸Ð»Ð¸ PDF"""
    try:
        if 'image' not in request.files:
            app.logger.error("No image part in request")
            return jsonify({"error": "No image part"}), 400
        
        file = request.files['image']
        if file.filename == '':
            app.logger.error("No selected file")
            return jsonify({"error": "No selected file"}), 400

        language = request.form.get('language', 'rus+eng')
        
        # ÐÐ¿ÑÐµÐ´ÐµÐ»ÑÐµÐ¼ ÑÐ¸Ð¿ ÑÐ°Ð¹Ð»Ð°
        file_data = file.read()
        file.seek(0)
        
        # ÐÐ¿ÑÐµÐ´ÐµÐ»ÑÐµÐ¼ MIME ÑÐ¸Ð¿
        mime_type = magic.from_buffer(file_data, mime=True)
        
        if mime_type == 'application/pdf':
            return jsonify({
                "error": "Please use /ocr/pdf endpoint for PDF files", 
                "status": "use_direct_endpoint"
            }), 400
        else:
            # ÐÐ±ÑÐ°Ð±Ð¾ÑÐºÐ° Ð¸Ð·Ð¾Ð±ÑÐ°Ð¶ÐµÐ½Ð¸Ð¹
            img = Image.open(io.BytesIO(file_data))
            img = np.array(img)

            if len(img.shape) > 2 and img.shape[2] == 4:
                img = Image.fromarray(img).convert('RGB')
                img = np.array(img)

            custom_config = r'--oem 1 --psm 3'
            text = pytesseract.image_to_string(img, lang=language, config=custom_config)
            
            app.logger.info(f"Successfully processed image: {file.filename}")
            return jsonify({
                "text": text.strip(),
                "status": "success",
                "language": language
            }), 200

    except Exception as e:
        app.logger.exception(f"Error processing file: {str(e)}")
        return jsonify({"error": "Internal server error"}), 500

@app.route('/ocr/pdf', methods=['POST'])
def ocr_pdf():
    """ÐÑÐ¸Ð½ÑÑÐ¾Ð½Ð½Ð°Ñ Ð¾Ð±ÑÐ°Ð±Ð¾ÑÐºÐ° PDF ÑÐ°Ð¹Ð»Ð°"""
    try:
        if 'file' not in request.files:
            return jsonify({"error": "No file provided"}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({"error": "No file selected"}), 400
        
        if not file.filename.lower().endswith('.pdf'):
            return jsonify({"error": "File must be PDF"}), 400
        
        language = request.form.get('language', 'rus+eng')
        
        file.seek(0, os.SEEK_END)
        file_size = file.tell()
        file.seek(0)
        
        if file_size > 50 * 1024 * 1024:
            return jsonify({"error": "File too large (max 50MB)"}), 413
        
        pdf_data = file.read()
        
        task = celery.send_task("app.ocr_app.process_entire_pdf_task", args=[pdf_data, language])
        
        app.logger.info(f"Started PDF processing task: {task.id}")
        
        return jsonify({
            "task_id": task.id,
            "status": "processing",
            "message": "PDF processing started",
            "monitor_url": f"/ocr/task/{task.id}"
        }), 202
        
    except Exception as e:
        app.logger.exception(f"Error starting PDF processing: {str(e)}")
        return jsonify({"error": str(e)}), 500

@app.route('/ocr/pdf/direct', methods=['POST'])
def ocr_pdf_direct():
    """Ð¡Ð¸Ð½ÑÑÐ¾Ð½Ð½Ð°Ñ Ð¾Ð±ÑÐ°Ð±Ð¾ÑÐºÐ° PDF (Ð´Ð»Ñ Ð¼Ð°Ð»ÐµÐ½ÑÐºÐ¸Ñ ÑÐ°Ð¹Ð»Ð¾Ð²)"""
    try:
        if 'file' not in request.files:
            return jsonify({"error": "No file provided"}), 400
        
        file = request.files['file']
        language = request.form.get('language', 'rus+eng')
        
        file.seek(0, os.SEEK_END)
        file_size = file.tell()
        file.seek(0)
        
        if file_size > 10 * 1024 * 1024:
            return jsonify({"error": "File too large for direct processing (max 10MB)"}), 413
        
        images = convert_from_bytes(file.read(), dpi=300, thread_count=2)
        
        results = []
        for i, image in enumerate(images, 1):
            custom_config = r'--oem 1 --psm 3'
            text = pytesseract.image_to_string(image, lang=language, config=custom_config)
            results.append({
                "page": i,
                "text": text.strip(),
                "status": "success"
            })
        
        app.logger.info(f"Direct PDF processing completed: {len(images)} pages")
        
        return jsonify({
            "status": "success",
            "total_pages": len(images),
            "results": results,
            "processing_time": "synchronous"
        })
        
    except Exception as e:
        app.logger.exception(f"Error in direct PDF processing: {str(e)}")
        return jsonify({"error": str(e)}), 500

@app.route('/ocr/task/<task_id>', methods=['GET'])
def get_task_status(task_id):
    """ÐÑÐ¾Ð²ÐµÑÐºÐ° ÑÑÐ°ÑÑÑÐ° Ð·Ð°Ð´Ð°ÑÐ¸"""
    try:
        task = AsyncResult(task_id)
        
        response = {
            "task_id": task_id,
            "status": task.status,
        }
        
        if task.status == 'SUCCESS':
            response["result"] = task.result
        elif task.status == 'FAILURE':
            response["error"] = str(task.result)
        elif task.status == 'PROGRESS':
            response.update(task.result)
        
        return jsonify(response)
        
    except Exception as e:
        app.logger.error(f"Error getting task status {task_id}: {str(e)}")
        return jsonify({"error": str(e)}), 500

@app.route('/ocr/queue/status', methods=['GET'])
def queue_status():
    """Ð¡ÑÐ°ÑÑÑ Ð¾ÑÐµÑÐµÐ´Ð¸ Ð¸ Ð²Ð¾ÑÐºÐµÑÐ¾Ð²"""
    try:
        inspector = celery.control.inspect()
        
        active_tasks = inspector.active() or {}
        scheduled_tasks = inspector.scheduled() or {}
        reserved_tasks = inspector.reserved() or {}
        
        return jsonify({
            "active_workers": len(active_tasks),
            "scheduled_tasks": len(scheduled_tasks),
            "reserved_tasks": len(reserved_tasks),
            "timestamp": time.time()
        })
        
    except Exception as e:
        app.logger.error(f"Error getting queue status: {str(e)}")
        return jsonify({"error": str(e)}), 500

@app.route('/health_check', methods=['GET'])
def health_check():
    """ÐÑÐ¾Ð²ÐµÑÐºÐ° Ð·Ð´Ð¾ÑÐ¾Ð²ÑÑ ÑÐµÑÐ²Ð¸ÑÐ°"""
    try:
        tesseract_version = str(pytesseract.get_tesseract_version())
    except Exception:
        tesseract_version = "not available"

    try:
        supported_languages = pytesseract.get_languages(config='')
    except Exception:
        supported_languages = []

    redis_status = "ok"
    try:
        celery.connection().connect()
    except Exception as e:
        redis_status = f"error: {str(e)}"

    health_data = {
        "status": "ok",
        "service": "OCR API with Queue",
        "version": "2.0.0",
        "tesseract_version": tesseract_version,
        "supported_languages": supported_languages,
        "environment": os.getenv("FLASK_ENV", "development"),
        "redis": redis_status,
        "features": ["image_ocr", "pdf_async", "pdf_sync", "task_queue"]
    }
    return jsonify(safe_serialize(health_data)), 200

@app.route('/', methods=['GET'])
def dashboard():
    """ÐÐ»Ð°Ð²Ð½Ð°Ñ ÑÑÑÐ°Ð½Ð¸ÑÐ° Ñ Ð¸Ð½ÑÐ¾ÑÐ¼Ð°ÑÐ¸ÐµÐ¹ Ð¾ ÑÐµÑÐ²Ð¸ÑÐµ"""
    try:
        tesseract_version = str(pytesseract.get_tesseract_version())
    except Exception:
        tesseract_version = "not available"

    try:
        supported_languages = pytesseract.get_languages(config='')
    except Exception:
        supported_languages = []

    info = {
        "environment": os.getenv("FLASK_ENV", "development"),
        "service": "VS_Lab OCR API with Queue",
        "status": "ok",
        "supported_languages": supported_languages,
        "tesseract_version": tesseract_version,
        "version": "2.0.0",
        "features": [
            "Single image OCR",
            "PDF async processing with Celery",
            "PDF sync processing (small files)",
            "Task status monitoring",
            "Queue management"
        ]
    }
    return render_template("index.html", info=info)

# ========================
# ÐÐÐÐ£Ð¡Ð
# ========================
if __name__ == '__main__':
    app.logger.info("Starting OCR API Server with Queue support")
    app.run(host='0.0.0.0', port=8080, debug=False)