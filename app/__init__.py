from flask import Flask
import os
from dotenv import load_dotenv
from app.extensions import db, migrate, ma, jwt, scheduler, redis_client as _redis_client
from app.utils.cleanup import cleanup_confirmed_applicants
from datetime import datetime, timedelta
from flask_cors import CORS

def create_app():
    from .routes.admin_routes import admin_bp              
    from .routes.auth_routes import auth_bp               
    from .routes.user_routes import user_bp, user_public_bp   
    from .routes.project_routes import project_public_bp, project_bp
    from .routes.statistik_routes import statistik_bp

    load_dotenv()
    
    app = Flask(__name__, instance_relative_config=True)

    app.config.from_object('config.Config')
    
    db.init_app(app)
    migrate.init_app(app, db)
    ma.init_app(app)
    jwt.init_app(app)

    CORS(
        app,
        resources=app.config.get('CORS_RESOURCES', {r"/api/*": {"origins": "*"}}),
        supports_credentials=app.config.get('CORS_SUPPORTS_CREDENTIALS', True),
        allow_headers=app.config.get('CORS_ALLOW_HEADERS', ['Content-Type', 'Authorization']),
        methods=app.config.get('CORS_METHODS', ['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS']),
    )

    # Initialize Redis client for token storage (if redis is available)
    try:
        from redis import Redis
        redis_instance = Redis.from_url(app.config.get('REDIS_URL'))
        from app import extensions as _ext
        _ext.redis_client = redis_instance
    except Exception:
        pass

    app.register_blueprint(admin_bp, url_prefix='/api/admin')      
    app.register_blueprint(auth_bp, url_prefix='/api/auth')        
    app.register_blueprint(user_bp, url_prefix='/api/user')        
    app.register_blueprint(project_bp, url_prefix='/api/project') 
    app.register_blueprint(project_public_bp, url_prefix='/api/projectPublic')
    app.register_blueprint(user_public_bp, url_prefix='/api/userPublic') 
    app.register_blueprint(statistik_bp, url_prefix='/api/statistik')

    with app.app_context():
        uploads_path = os.path.join(app.static_folder, 'uploads', 'avatars')
        cv_path = os.path.join(app.static_folder, 'uploads', 'cv')
        for path in [app.instance_path, uploads_path, cv_path]:
            if not os.path.exists(path):
                os.makedirs(path)

    try:
        scheduler.add_job(
            func=lambda: cleanup_confirmed_applicants(days_to_keep=7, app=app),
            trigger='cron',
            hour=0, minute=0,
            id='cleanup_confirmed_applicants_daily',
            replace_existing=True,
            next_run_time=datetime.utcnow() + timedelta(seconds=5)
        )
        if not getattr(scheduler, 'running', False):
            scheduler.start()
    except Exception:
        pass

    return app