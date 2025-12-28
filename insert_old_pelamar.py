from app import create_app
from app.extensions import db
from app.models.pelamar_model import Pelamar
from werkzeug.security import generate_password_hash
from datetime import datetime, timedelta
import os

NUM = 5

if __name__ == "__main__":
    app = create_app()
    with app.app_context():
        cv_dir = os.path.join(app.static_folder, 'uploads', 'cv')
        os.makedirs(cv_dir, exist_ok=True)

        created = []
        for i in range(1, NUM + 1):
            username = f'dummy_pelamar_old_{i}'
            # avoid duplicates
            if Pelamar.query.filter_by(username=username).first():
                print(f"skipping existing: {username}")
                continue

            filename = f'{username}_cv.pdf'
            file_path = os.path.join(cv_dir, filename)
            # create a small dummy CV file so cleanup can remove it
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write('Dummy CV for testing cleanup\n')
            except Exception as e:
                print('failed create dummy cv file:', e)

            applicant = Pelamar(
                name=f'Dummy Pelamar {i}',
                username=username,
                password=generate_password_hash('password123'),
                generation='2025',
                bio='Dummy bio for cleanup test',
                email=f'{username}@example.com',
                cv_file=filename,
                status='accepted' if i % 2 == 0 else 'rejected',
                created_at=datetime.utcnow() - timedelta(days=18)
            )
            db.session.add(applicant)
            created.append(username)

        try:
            db.session.commit()
            print('Created dummy pelamar:', created)
        except Exception as e:
            db.session.rollback()
            print('DB commit error:', e)
