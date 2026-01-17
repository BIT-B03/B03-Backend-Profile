from flask import request, jsonify, current_app
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from app.models.pelamar_model import Pelamar
from app.models.user_model import User
from app.extensions import db
from flask_jwt_extended import create_access_token
from flask import current_app
import os
from app.schemas.auth_schema import RegisterResponseSchema, LoginResponseSchema, LogoutResponseSchema
from app.models.setting_model import AppSetting
from app.utils.id_hash import encode_id

def register_controller():
    name = request.form.get('name')
    username = request.form.get('username')
    password = request.form.get('password')
    confirm_password = request.form.get('confirm_password')
    generation = AppSetting.get('default_generation')
    email = request.form.get('email', f"{username}@community.com")
    bio = request.form.get('bio')
    cv_file = request.files.get('cv_file')

    if not all([name, username, password, confirm_password, cv_file]):
        return jsonify({'error': 'Semua field dan file CV wajib diisi.'}), 400
    if 'generation' in request.form:
        return jsonify({'error': 'Field generation tidak diizinkan. Generation diatur oleh admin.'}), 400
    if not generation:
        return jsonify({'error': 'Generation belum diset oleh admin. Silakan hubungi admin.'}), 400
    if Pelamar.query.filter_by(username=username).first() or User.query.filter_by(username=username).first():
        return jsonify({'error': 'Username sudah digunakan.'}), 400
    if Pelamar.query.filter_by(email=email).first() or User.query.filter_by(email=email).first():
        return jsonify({'error': 'Email sudah digunakan.'}), 400
    if password != confirm_password:
        return jsonify({'error': 'Password tidak cocok.'}), 400
    if len(password) < 6:
        return jsonify({'error': 'Password minimal 6 karakter.'}), 400
    if not cv_file.filename.lower().endswith('.pdf'):
        return jsonify({'error': 'CV harus berupa file PDF.'}), 400

    filename = secure_filename(f"{username}_cv.pdf")
    cv_folder = os.path.join(current_app.static_folder, 'uploads', 'cv')
    os.makedirs(cv_folder, exist_ok=True)
    cv_path = os.path.join(cv_folder, filename)
    cv_file.save(cv_path)

    hashed_password = generate_password_hash(password)
    applicant = Pelamar(
        name=name,
        username=username,
        password=hashed_password,
        generation=generation,
        bio=bio,
        email=email,
        cv_file=cv_path,
        status='pending'
    )
    db.session.add(applicant)
    try:
        db.session.commit()
        payload = {
            'message': 'Pendaftaran berhasil! Menunggu konfirmasi admin.',
            'user_id': str(applicant.id),
            'hashed_id': encode_id(applicant.id)
        }
        data = RegisterResponseSchema().dump(payload)
        return jsonify(data), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Terjadi kesalahan: {e}'}), 500

def login_controller():
    data = request.get_json()
    if not data:
        return jsonify({'error': 'No input data provided'}), 400
    username = data.get('username')
    password = data.get('password')
    if not username or not password:
        return jsonify({'error': 'Username dan password wajib diisi.'}), 400

    super_username = current_app.config.get('SUPERADMIN_USERNAME')
    super_password = current_app.config.get('SUPERADMIN_PASSWORD')
    if username == super_username and password == super_password:
        access_token = create_access_token(
            identity='Superuser',
            additional_claims={'role': 'superuser'}
        )
        payload = {
            'access_token': access_token,
            'user_id': 'superuser',
            'role': 'superuser',
            'name': current_app.config.get('SUPERADMIN_NAME'),
            'email': current_app.config.get('SUPERADMIN_EMAIL')
        }
        data = LoginResponseSchema().dump(payload)
        return jsonify(data)

    user = User.query.filter_by(username=username).first()
    if user and check_password_hash(user.password, password):
        claims = {
            'role': user.role,
            'position': user.position,
        }
        access_token = create_access_token(identity=str(user.id), additional_claims=claims)
        payload = {
            'access_token': access_token,
            'user_id': str(user.id),
            'role': user.role,
            'position': user.position,
            'name': user.name,
            'email': user.email,
        }
        data = LoginResponseSchema().dump(payload)
        return jsonify(data)
    else:
        return jsonify({'error': 'Username atau password salah.'}), 401

def logout_controller():
    payload = {'message': 'Anda berhasil logout.'}
    data = LogoutResponseSchema().dump(payload)
    return jsonify(data)
