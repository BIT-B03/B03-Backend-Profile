from flask import request, jsonify, current_app
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from app.models.pelamar_model import Pelamar
from app.models.user_model import User
from app.extensions import db
from flask_jwt_extended import create_access_token
from flask import current_app
import os

def register_controller():
    # multipart/form-data: data + file
    name = request.form.get('name')
    username = request.form.get('username')
    password = request.form.get('password')
    confirm_password = request.form.get('confirm_password')
    generation = request.form.get('generation')
    email = request.form.get('email', f"{username}@community.com")
    bio = request.form.get('bio')
    cv_file = request.files.get('cv_file')

    # Validasi input
    if not all([name, username, password, confirm_password, generation, cv_file]):
        return jsonify({'error': 'Semua field dan file CV wajib diisi.'}), 400
    if Pelamar.query.filter_by(username=username).first() or User.query.filter_by(username=username).first():
        return jsonify({'error': 'Username sudah digunakan.'}), 400
    if Pelamar.query.filter_by(email=email).first() or User.query.filter_by(email=email).first():
        return jsonify({'error': 'Email sudah digunakan.'}), 400
    if password != confirm_password:
        return jsonify({'error': 'Password tidak cocok.'}), 400
    if len(password) < 6:
        return jsonify({'error': 'Password minimal 6 karakter.'}), 400
    if cv_file.filename.split('.')[-1].lower() != 'pdf':
        return jsonify({'error': 'CV harus berupa file PDF.'}), 400

    # Simpan file CV
    filename = secure_filename(f"{username}_cv.pdf")
    cv_folder = os.path.join(current_app.root_path, '..', 'static', 'uploads', 'cv')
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
        return jsonify({'message': 'Pendaftaran berhasil! Menunggu konfirmasi admin.'}), 201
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
    super_email = current_app.config.get('SUPERADMIN_EMAIL')
    super_name = current_app.config.get('SUPERADMIN_NAME')
    super_generation = current_app.config.get('SUPERADMIN_GENERATION')
    if username == super_username and password == super_password:
        access_token = create_access_token(
            identity='superuser',
            additional_claims={'role': 'superuser'}
        )
        return jsonify({
            'access_token': access_token,
            'user_id': 'superadmin',
            'role': 'superuser',
            'name': super_name,
            'email': super_email
        })

    user = User.query.filter_by(username=username).first()
    if user and check_password_hash(user.password, password):
        access_token = create_access_token(identity=str(user.id), additional_claims={'role': user.role})
        return jsonify({
            'access_token': access_token,
            'user_id': user.id,
            'role': user.role
        })
    else:
        return jsonify({'error': 'Login gagal.'}), 401

def logout_controller():
    # Logout pada JWT cukup di client (hapus token), tidak perlu session.clear()
    return jsonify({'message': 'Anda berhasil logout.'})
