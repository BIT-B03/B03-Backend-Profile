import os
from datetime import timedelta
from dotenv import load_dotenv
load_dotenv()

class Config:
    SECRET_KEY = os.getenv('SECRET_KEY', 'super-secret-key')
    DB_NAME = os.getenv('DB_NAME')
    DB_FOLDER = os.getenv('DB_FOLDER')
    # Use config file location as project base so DB path is stable regardless of current working directory
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    SQLALCHEMY_DATABASE_URI = f"sqlite:///{os.path.join(BASE_DIR, DB_FOLDER, DB_NAME)}"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    PYTHONPATH = os.getenv('PYTHONPATH', '.')

    # Superadmin variables
    SUPERADMIN_USERNAME = os.getenv('SUPERADMIN_USERNAME')
    SUPERADMIN_PASSWORD = os.getenv('SUPERADMIN_PASSWORD')
    SUPERADMIN_EMAIL = os.getenv('SUPERADMIN_EMAIL')
    SUPERADMIN_NAME = os.getenv('SUPERADMIN_NAME')
    SUPERADMIN_GENERATION = os.getenv('SUPERADMIN_GENERATION')

    # Redis for password reset tokens
    REDIS_URL = os.getenv('REDIS_URL', 'redis://localhost:6379/0')
    PASSWORD_RESET_TOKEN_TTL = int(os.getenv('PASSWORD_RESET_TOKEN_TTL', '900'))

    # JWT access token expiry (login)
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=int(os.getenv('JWT_ACCESS_TOKEN_HOURS', '12')))

    #Password Hashing
    PASSWORD_RESET_TOKEN_BYTES = int(os.getenv('PASSWORD_RESET_TOKEN_BYTES', '64'))


    # Email sending configuration
    EMAIL_SENDER = os.getenv('EMAIL_SENDER', 'console') 
    SMTP_HOST = os.getenv('SMTP_HOST', '')
    SMTP_PORT = int(os.getenv('SMTP_PORT', '587'))
    SMTP_USERNAME = os.getenv('SMTP_USERNAME', '')
    SMTP_PASSWORD = os.getenv('SMTP_PASSWORD', '')
    SMTP_USE_TLS = os.getenv('SMTP_USE_TLS', 'true').lower() in ['1', 'true', 'yes']
    SMTP_USE_SSL = os.getenv('SMTP_USE_SSL', 'false').lower() in ['1', 'true', 'yes']
    SMTP_TIMEOUT = int(os.getenv('SMTP_TIMEOUT', '10'))
    SMTP_DEBUG = int(os.getenv('SMTP_DEBUG', '0'))
    SMTP_FROM_EMAIL = os.getenv('SMTP_FROM_EMAIL', 'no-reply@example.com')
    SMTP_FROM_NAME = os.getenv('SMTP_FROM_NAME', 'Community Support')

    # Frontend integration for reset password link
    RESET_PASSWORD_FRONTEND_URL = os.getenv('RESET_PASSWORD_FRONTEND_URL', '')  
    API_BASE_URL = os.getenv('API_BASE_URL', '') 

    INTERVALS = 86400

    # Forgot-password rate limiting (resend & abuse protection)
    FP_PER_IP_LIMIT = int(os.getenv('FP_PER_IP_LIMIT', '5'))
    FP_PER_IP_WINDOW = int(os.getenv('FP_PER_IP_WINDOW', '900'))  # 15 minutes
    FP_PER_EMAIL_LIMIT = int(os.getenv('FP_PER_EMAIL_LIMIT', '3'))
    FP_PER_EMAIL_WINDOW = int(os.getenv('FP_PER_EMAIL_WINDOW', '900'))  # 15 minutes
    FP_PER_EMAIL_DAILY_LIMIT = int(os.getenv('FP_PER_EMAIL_DAILY_LIMIT', '10'))
    FP_EMAIL_COOLDOWN_SECONDS = int(os.getenv('FP_EMAIL_COOLDOWN_SECONDS', '60'))

    # CORS configuration
    FRONTEND_ORIGINS = os.getenv('FRONTEND_ORIGINS', '').strip()
    CORS_ORIGINS = (
        [o.strip() for o in FRONTEND_ORIGINS.split(',') if o.strip()]
        if FRONTEND_ORIGINS
        else ['http://localhost:3000', 'http://localhost:5173']
    )

    CORS_SUPPORTS_CREDENTIALS = os.getenv('CORS_SUPPORTS_CREDENTIALS', 'true').lower() in ['1', 'true', 'yes']
    if '*' in CORS_ORIGINS:
        CORS_SUPPORTS_CREDENTIALS = False

    CORS_ALLOW_HEADERS = [h.strip() for h in os.getenv('CORS_ALLOW_HEADERS', 'Content-Type,Authorization').split(',') if h.strip()]
    CORS_METHODS = [m.strip() for m in os.getenv('CORS_METHODS', 'GET,POST,PUT,PATCH,DELETE,OPTIONS').split(',') if m.strip()]
    CORS_RESOURCES = {r"/api/*": {"origins": CORS_ORIGINS}}