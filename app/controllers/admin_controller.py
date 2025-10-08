from flask import jsonify, request, abort
from sqlalchemy.exc import IntegrityError
from app.models.user_model import User
from app.models.project_model import Project
from app.models.pelamar_model import Pelamar
from app.extensions import db
from sqlalchemy.orm import joinedload
from app.utils.auth import role_required

# List pendaftar
def list_pelamar_controller():
    sort_by = request.args.get('sort_by', 'created_at')
    order = request.args.get('order', 'desc')
    query = Pelamar.query.filter_by(status = 'pending')
    if sort_by in ['name', 'generation', 'created_at']:
        column = getattr(Pelamar, sort_by)
        if order == 'asc':
            query = query.order_by(column.asc())
        else:
            query = query.order_by(column.desc())
    pelamar = query.all()
    return jsonify([
        {
            'id': a.id,
            'name': a.name,
            'username': a.username,
            'generation': a.generation,
            'email': a.email,
            'bio': a.bio,
            'cv_file': a.cv_file,
            'created_at': a.created_at.isoformat() if a.created_at else None,
        } for a in pelamar
    ])

# Konfirmasi pendaftar
def confirm_pelamar_controller(id_pelamar):
    pelamar = Pelamar.query.get_or_404(id_pelamar)
    if pelamar.status == 'accepted':
        return jsonify({'message': 'Pendaftar sudah diterima.'}), 400
    user = User(
        name=pelamar.name,
        username=pelamar.username,
        password=pelamar.password,
        generation=pelamar.generation,
        bio=pelamar.bio,
        email=pelamar.email,
    )
    db.session.add(user)
    pelamar.status = 'accepted'
    try:
        db.session.commit()
        return jsonify({'message': 'Pendaftar berhasil diterima.'}), 200
    except IntegrityError as ie:
        db.session.rollback()
        return jsonify({'error': 'Username atau email sudah digunakan.', 'detail': str(ie.orig)}), 409
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Terjadi kesalahan: {e}'}), 500
    
def reject_pelamar_controller(id_pelamar):
    pelamar = Pelamar.query.get_or_404(id_pelamar)
    try:
        db.session.delete(pelamar)
        db.session.commit()
        return jsonify({'message': 'Pendaftar berhasil dihapus.'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Gagal reject: {e}'}), 500

def manage_members_controller():
    members = User.query.filter(User.role != 'superadmin').order_by(User.generation, User.name).all()
    return jsonify([
        {
            'id': m.id,
            'name': m.name,
            'username': m.username,
            'generation': m.generation,
            'email': m.email,
            'role': m.role
        } for m in members
    ])

def change_user_role_controller(user_id):
    data = request.get_json()
    if not data:
        return jsonify({'error': 'No input data provided'}), 400
    new_role = data.get('new_role')
    if not new_role:
        return jsonify({'error': 'new_role wajib diisi.'}), 400
    user = User.query.filter_by(id=user_id).first()
    if not user:
        return jsonify({'error': 'User tidak ditemukan.'}), 404
    if user.role == 'superadmin':
        return jsonify({'error': 'Tidak dapat mengubah role superadmin.'}), 403
    user.role = new_role
    try:
        db.session.commit()
        return jsonify({'message': f'Role user {user.username} berhasil diubah menjadi {new_role}.'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Gagal mengubah role: {e}'}), 500

# [READ] User by ID (Admin Only)
@role_required("admin", "superadmin")
def get_user_by_id_admin_controller(user_id):
    try:
        if request.method != 'GET':
            return jsonify({"message": "Method Not Allowed"}), 405

        user = User.query.options(joinedload(User.sosmed)).get(user_id)
        if not user:
            return jsonify({"message": f"User dengan ID {user_id} tidak ditemukan"}), 404

        return jsonify({
            "message": "Data user berhasil diambil",
            "data": {
                'id': user.id,
                'name': user.name,
                'username': user.username,
                'email': user.email,
                'generation': user.generation,
                'bio': user.bio,
                'role': user.role,
                'position': user.position,
                'avatar_url': user.avatar_url,
                'created_at': user.created_at.isoformat() if user.created_at else None,
            }
        }), 200

    except Exception as e:
        return jsonify({"message": f"Terjadi kesalahan server: {str(e)}"}), 500
