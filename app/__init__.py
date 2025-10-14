from flask import Flask
import os
from dotenv import load_dotenv
from app.extensions import db, migrate, ma, jwt

def create_app():
    # Import semua blueprint yang diperlukan
    from .routes.guest_routes import guest_bp
    from .routes.admin_routes import admin_bp
    from .routes.auth_routes import auth_bp

    load_dotenv()
    
    app = Flask(__name__, instance_relative_config=True)

    # Muat konfigurasi dari objek string
    app.config.from_object('config.Config')
    
    # Inisialisasi ekstensi dengan aplikasi
    db.init_app(app)
    migrate.init_app(app, db)
    ma.init_app(app)
    jwt.init_app(app)

    # Registrasi semua Blueprint untuk API (ini bagian yang digabungkan)
    app.register_blueprint(guest_bp, url_prefix='/api/guest')
    app.register_blueprint(admin_bp, url_prefix='/api/admin')
    app.register_blueprint(auth_bp, url_prefix='/api/auth')

    # Pastikan direktori instance dan uploads ada
    with app.app_context():
        uploads_path = os.path.join(app.static_folder, 'uploads', 'avatars')
        cv_path = os.path.join(app.static_folder, 'uploads', 'cv')
        # Note: 'app.instance_path' ditambahkan untuk kelengkapan
        for path in [app.instance_path, uploads_path, cv_path]:
            if not os.path.exists(path):
                os.makedirs(path)

    return app