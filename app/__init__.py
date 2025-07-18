from flask import Flask
from app.extensions import db, migrate, ma, jwt
import os
from config import Config
from dotenv import load_dotenv

def create_app():
    from app.routes.admin_routes import admin_bp
    from app.routes.auth_rouotes import auth_bp
    from app.models.user_model import User
    from werkzeug.security import generate_password_hash

    load_dotenv()
    app = Flask(__name__)
    app.config.from_object(Config)
    db.init_app(app)
    migrate.init_app(app, db)
    ma.init_app(app)
    jwt.init_app(app)

    #APi routes
    app.register_blueprint(admin_bp, url_prefix='/api/admin')
    app.register_blueprint(auth_bp, url_prefix='/api/auth')

    # Pastikan direktori instance dan uploads ada
    instance_path = os.path.join(app.root_path, '..', 'instance')
    uploads_path = os.path.join(app.root_path, '..', 'static', 'uploads', 'avatars')
    for path in [instance_path, uploads_path]:
        if not os.path.exists(path):
            os.makedirs(path)

    return app