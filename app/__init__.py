import os
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv
from flask import Flask, jsonify
from flask_cors import CORS
from werkzeug.middleware.proxy_fix import ProxyFix

from app.extensions import db, jwt, ma, migrate, scheduler
from app.utils.auth import is_token_revoked
from app.utils.cleanup import cleanup_confirmed_applicants


def _validate_production_secret_key(app: Flask) -> None:
    """Fail fast in production when SECRET_KEY is empty, default, or shorter than 32 chars."""
    flask_env = (os.getenv('FLASK_ENV') or '').strip().lower()
    is_non_prod = bool(
        app.config.get('TESTING')
        or app.debug
        or flask_env in {'development', 'dev', 'testing'}
    )
    if is_non_prod:
        return

    secret = app.config.get('SECRET_KEY') or ''
    if not isinstance(secret, str) or not secret.strip() or secret == 'super-secret-key' or len(secret) < 32:  # noqa: S105
        raise RuntimeError(
            'Invalid SECRET_KEY for production: must be non-default and at least 32 characters.'
        )


def create_app(config_object='config.Config', config_override=None):
    from .routes.admin_routes import admin_bp
    from .routes.auth_routes import auth_bp
    from .routes.project_routes import project_bp, project_public_bp
    from .routes.statistik_routes import statistik_bp
    from .routes.user_routes import user_bp, user_public_bp

    load_dotenv()

    app = Flask(__name__, instance_relative_config=True)

    app.config.from_object(config_object)
    if config_override:
        app.config.update(config_override)

    _validate_production_secret_key(app)

    trusted_proxies = int(app.config.get('TRUSTED_PROXY_COUNT', 0) or 0)
    if trusted_proxies > 0:
        app.wsgi_app = ProxyFix(
            app.wsgi_app,
            x_for=trusted_proxies,
            x_proto=trusted_proxies,
            x_host=trusted_proxies,
            x_port=trusted_proxies,
        )

    db.init_app(app)
    migrate.init_app(app, db)
    ma.init_app(app)
    jwt.init_app(app)

    @jwt.token_in_blocklist_loader
    def _check_if_token_revoked(_jwt_header, jwt_payload):
        return is_token_revoked(jwt_payload.get('jti'))

    @jwt.revoked_token_loader
    def _revoked_token_response(_jwt_header, _jwt_payload):
        return jsonify({
            'success': False,
            'message': 'Token tidak valid atau telah kedaluwarsa. Silakan login kembali.',
        }), 401

    CORS(
        app,
        resources=app.config.get('CORS_RESOURCES', {r'/api/*': {'origins': '*'}}),
        supports_credentials=app.config.get('CORS_SUPPORTS_CREDENTIALS', True),
        allow_headers=app.config.get('CORS_ALLOW_HEADERS', ['Content-Type', 'Authorization']),
        methods=app.config.get('CORS_METHODS', ['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS']),
    )

    # Initialize Redis client for token storage (skipped during TESTING; test fixture injects fakeredis)
    if app.config.get('TESTING'):
        from app import extensions as _ext

        _ext.redis_client = None
    else:
        try:
            from redis import Redis

            redis_instance = Redis.from_url(app.config.get('REDIS_URL'))
            from app import extensions as _ext

            _ext.redis_client = redis_instance
        except Exception as exc:
            app.logger.warning('Failed to initialize Redis client: %s', exc)

    app.register_blueprint(admin_bp, url_prefix='/api/admin')
    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    app.register_blueprint(user_bp, url_prefix='/api/user')
    app.register_blueprint(project_bp, url_prefix='/api/project')
    app.register_blueprint(project_public_bp, url_prefix='/api/projectPublic')
    app.register_blueprint(user_public_bp, url_prefix='/api/userPublic')
    app.register_blueprint(statistik_bp, url_prefix='/api/statistik')

    if not app.config.get('TESTING'):
        with app.app_context():
            uploads_path = os.path.join(app.static_folder, 'uploads', 'avatars')
            cv_path = os.path.join(app.static_folder, 'uploads', 'cv')
            for path in [app.instance_path, uploads_path, cv_path]:
                if not os.path.exists(path):
                    os.makedirs(path)

    if app.config.get('ENABLE_SCHEDULER', True) and not app.config.get('TESTING', False):
        try:
            scheduler.add_job(
                func=lambda: cleanup_confirmed_applicants(days_to_keep=7, app=app),
                trigger='cron',
                hour=0,
                minute=0,
                id='cleanup_confirmed_applicants_daily',
                replace_existing=True,
                next_run_time=datetime.now(timezone.utc) + timedelta(seconds=5),
            )
            if not getattr(scheduler, 'running', False):
                scheduler.start()
        except Exception as exc:
            app.logger.warning('Failed to start background scheduler: %s', exc)

    return app
