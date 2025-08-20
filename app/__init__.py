from flask import Flask

def create_app():
    app = Flask(__name__)
    app.config['UPLOAD_FOLDER'] = 'uploads'
    from app.routes import main_bp
    app.register_blueprint(main_bp)
    return app
