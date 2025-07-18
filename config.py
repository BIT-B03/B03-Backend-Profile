import os
from dotenv import load_dotenv
load_dotenv()

class Config:
    SECRET_KEY = os.getenv('SECRET_KEY', 'super-secret-key')
    SQLALCHEMY_DATABASE_URI = os.getenv('SQLALCHEMY_DATABASE_URI', 'sqlite:///instance/community.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    PYTHONPATH = os.getenv('PYTHONPATH', '.')

    # Superadmin variables
    SUPERADMIN_USERNAME = os.getenv('SUPERADMIN_USERNAME')
    SUPERADMIN_PASSWORD = os.getenv('SUPERADMIN_PASSWORD')
    SUPERADMIN_EMAIL = os.getenv('SUPERADMIN_EMAIL')
    SUPERADMIN_NAME = os.getenv('SUPERADMIN_NAME')
    SUPERADMIN_GENERATION = os.getenv('SUPERADMIN_GENERATION')