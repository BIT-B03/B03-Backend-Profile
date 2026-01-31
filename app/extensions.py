from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_marshmallow import Marshmallow
from flask_jwt_extended import JWTManager
from apscheduler.schedulers.background import BackgroundScheduler
from typing import Optional

try:
	# Optional dependency; initialized in app factory
	import redis  # type: ignore
except Exception:  # pragma: no cover - redis may not be installed in some envs
	redis = None  # fallback placeholder to avoid import error at import time

db = SQLAlchemy()
migrate = Migrate()
ma = Marshmallow()
jwt = JWTManager()
scheduler = BackgroundScheduler()

# Global Redis client holder (initialized in create_app)
redis_client: Optional["redis.Redis"] = None