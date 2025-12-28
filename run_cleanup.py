from app import create_app
from app.utils.cleanup import cleanup_confirmed_applicants

app = create_app()
with app.app_context():
    print(cleanup_confirmed_applicants(days_to_keep=7, app=app))