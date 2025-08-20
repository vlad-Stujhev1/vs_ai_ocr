import os
import io
import logging
from logging.handlers import RotatingFileHandler
from flask import Flask, request, jsonify, render_template
import numpy as np
from PIL import Image
import pytesseract

# œÛÚ¸ Í tesseract
pytesseract.pytesseract.tesseract_cmd = r"/usr/bin/tesseract"

app = Flask(__name__)

# ========================
# ÀŒ√»–Œ¬¿Õ»≈
# ========================
log_dir = os.path.join(os.path.dirname(__file__), "logs")
os.makedirs(log_dir, exist_ok=True)

log_handler = RotatingFileHandler(
    os.path.join(log_dir, "ocr_api.log"),
    maxBytes=10*1024*1024,  # 10 MB
    backupCount=5
)
log_handler.setFormatter(logging.Formatter(
    '[%(asctime)s] %(levelname)s in %(module)s: %(message)s'
))
app.logger.addHandler(log_handler)
app.logger.setLevel(logging.INFO)

# ========================
# ¡≈«Œœ¿—Õ¿ﬂ —≈–»¿À»«¿÷»ﬂ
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
# ›ÕƒœŒ»Õ“ /OCR (POST)
# ========================
@app.route('/ocr', methods=['POST'])
def ocr():
    try:
        if 'image' not in request.files:
            app.logger.error("No image part in request")
            return jsonify({"error": "No image part"}), 400
        
        file = request.files['image']
        if file.filename == '':
            app.logger.error("No selected file")
            return jsonify({"error": "No selected file"}), 400

        img = Image.open(io.BytesIO(file.read()))
        img = np.array(img)

        # RGBA -> RGB
        if len(img.shape) > 2 and img.shape[2] == 4:
            img = Image.fromarray(img).convert('RGB')
            img = np.array(img)

        custom_config = r'--oem 1 --psm 3'
        text = pytesseract.image_to_string(img, lang="rus+eng", config=custom_config)
        app.logger.info(f"Successfully processed image: {file.filename}")
        return jsonify({"text": text.strip()}), 200

    except Exception as e:
        app.logger.exception(f"Error processing image: {str(e)}")
        return jsonify({"error": "Internal server error"}), 500

# ========================
# ›ÕƒœŒ»Õ“ /HEALTH_CHECK
# ========================
@app.route('/health_check', methods=['GET'])
def health_check():
    try:
        tesseract_version = str(pytesseract.get_tesseract_version())
    except Exception:
        tesseract_version = "not available"

    try:
        supported_languages = pytesseract.get_languages(config='')
    except Exception:
        supported_languages = []

    health_data = {
        "status": "ok",
        "service": "OCR API",
        "version": "1.0.0",
        "tesseract_version": tesseract_version,
        "supported_languages": supported_languages,
        "environment": os.getenv("FLASK_ENV", "development")
    }
    return jsonify(safe_serialize(health_data)), 200

# ========================
# ›ÕƒœŒ»Õ“ / (‰‡¯·Ó‰)
# ========================
@app.route('/', methods=['GET'])
def dashboard():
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
        "service": "VS_Lab OCR API",
        "status": "ok",
        "supported_languages": supported_languages,
        "tesseract_version": tesseract_version,
        "version": "1.0.0"
    }
    return render_template("index.html", info=info)

# ========================
# «¿œ”— 
# ========================
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8080)
