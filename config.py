import os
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

    INTERVALS = 86400