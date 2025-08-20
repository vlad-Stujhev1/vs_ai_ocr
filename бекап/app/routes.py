from flask import Blueprint, render_template, request
import pytesseract
from PIL import Image
import os

main_bp = Blueprint('main', __name__)

@main_bp.route("/")
def index():
    return render_template("index.html")

@main_bp.route("/health_check")
def health_check():
    return {
        "environment": "development",
        "service": "vs_lab OCR",
        "status": "ok",
        "supported_languages": ["eng", "osd", "rus"],
        "tesseract_version": str(pytesseract.get_tesseract_version()),
        "version": "1.0.0"
    }

@main_bp.route("/ocr", methods=["POST"])
def ocr():
    if 'file' not in request.files:
        return "No file uploaded", 400
    file = request.files['file']
    img = Image.open(file.stream)
    text = pytesseract.image_to_string(img, lang='rus+eng')
    return render_template("result.html", text=text)
