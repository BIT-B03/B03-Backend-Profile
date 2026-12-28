from flask import jsonify, request, abort, send_file, current_app
import os
from sqlalchemy.exc import IntegrityError
from app.models.user_model import User
from app.models.project_model import Project
from app.models.pelamar_model import Pelamar
from app.extensions import db
from sqlalchemy.orm import joinedload
from app.schemas.pelamar_schema import PelamarListSchema
from app.schemas.user_schema import UserAdminListSchema, UserDetailSchema, AdminUserUpdateSchema
from app.models.setting_model import AppSetting
from app.schemas.setting_schema import PelamarRetentionSchema
from app.schemas.setting_schema import PelamarRetentionSchema, DefaultGenerationSchema
from app.utils.id_hash import encode_id
from datetime import datetime, timedelta
from flask_jwt_extended import get_jwt
from app.utils.email_service import get_email_service
from app.utils.error_handler import get_request_id
from marshmallow import ValidationError, EXCLUDE
from werkzeug.utils import secure_filename
from app.utils.file_ops import _save_upload, _resolve_static_abs, delete_files
from app.utils.query_utils import query_user_list_with_meta

# Validator 
ROLE_ALLOWED = {"user", "admin", "superuser"}
POSITION_ALLOWED = {"Mentor", "Coordinator", "Co-coordinator", "Members"}
POSITION_NORMALIZE_MAP = {
    'mentor': 'Mentor',
    'pembimbing': 'Mentor',
    'coordinator': 'Coordinator',
    'koordinator': 'Coordinator',
    'kordinator': 'Coordinator',
    'co-coordinator': 'Co-coordinator',
    'co coordinator': 'Co-coordinator',
    'members': 'Members',
    'member': 'Members',
}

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
    data = PelamarListSchema(many=True).dump(pelamar)
    return jsonify(data)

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
    db.session.delete(pelamar)
    try:
        db.session.commit()
        try:
            svc = get_email_service()
            svc.send_application_accepted(user.email, user.name)
        except Exception:
            current_app.logger.exception('Failed to send acceptance email request_id=%s', get_request_id())
        return jsonify({'message': 'Pendaftar berhasil diterima.', 'user_id': str(user.id), 'hashed_id': encode_id(user.id)}), 200
    except IntegrityError as ie:
        db.session.rollback()
        return jsonify({'error': 'Username atau email sudah digunakan.', 'detail': str(ie.orig)}), 409
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Terjadi kesalahan: {e}'}), 500
    
def reject_pelamar_controller(id_pelamar):
    pelamar = Pelamar.query.get_or_404(id_pelamar)
    try:
        pelamar.status = 'rejected'
        db.session.commit()
        try:
            svc = get_email_service()
            svc.send_application_rejected(pelamar.email, pelamar.name)
        except Exception:
            current_app.logger.exception('Failed to send rejection email request_id=%s', get_request_id())
        return jsonify({'message': 'Status pendaftar berhasil diubah menjadi rejected.'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Gagal reject: {e}'}), 500

def manage_members_controller():
    try:
        base_query = User.query.filter(User.role != 'superuser')
        try:
            members, total_count, meta = query_user_list_with_meta(base_query, request.args, order_mode='generation_name')
        except ValueError as err:
            return jsonify({"message": str(err)}), 400
        except Exception as err:
            return jsonify({"message": f"Terjadi kesalahan server: {str(err)}"}), 500

        data = UserAdminListSchema(many=True).dump(members)
        return jsonify({
            "message": "Data user berhasil diambil",
            "count": total_count,
            "data": data,
            "meta": meta,
        }), 200
    except Exception as e:
        return jsonify({"message": f"Terjadi kesalahan server: {str(e)}"}), 500

def update_members_controller(user_id):
    data = request.get_json() or {}
    claims = get_jwt()
    requester_role = claims.get('role')

    user = User.query.filter_by(id=user_id).first()
    if not user:
        return jsonify({'error': 'User tidak ditemukan.'}), 404

    def _normalize_role(val):
        if val is None:
            return None
        v = str(val).strip().lower()
        return v if v in ROLE_ALLOWED else None

    def _normalize_position(val):
        if val is None:
            return None
        v = str(val).strip().lower()
        return POSITION_NORMALIZE_MAP.get(v)

    role_raw = data.get('role') or data.get('new_role')
    position_raw = data.get('position')
    role_canonical = _normalize_role(role_raw)
    position_canonical = _normalize_position(position_raw)

    if role_raw is not None and role_canonical is None:
        return jsonify({'error': 'Role tidak valid.', 'allowed': sorted(list(ROLE_ALLOWED))}), 400
    if position_raw is not None and position_canonical is None:
        return jsonify({'error': 'Position tidak valid.', 'allowed': sorted(list(POSITION_ALLOWED))}), 400

    if requester_role == 'superuser':
        try:
            schema = AdminUserUpdateSchema(unknown=EXCLUDE)
            payload = schema.load(data or {})
        except ValidationError as err:
            return jsonify({'error': 'Validation failed', 'detail': err.messages}), 400

        new_role = role_canonical
        new_position = position_canonical

        if user.role == 'superuser' and new_role:
            return jsonify({'error': 'Tidak dapat mengubah role pengguna superuser.'}), 403

        for field, value in payload.items():
            if field == 'description':
                setattr(user, 'deskripsi', value)
            else:
                setattr(user, field, value)

        if new_position is not None:
            user.position = new_position
        if new_role is not None:
            user.role = new_role

        try:
            db.session.commit()
            return jsonify({'message': 'Data pengguna berhasil diperbarui oleh superuser.'}), 200
        except Exception as e:
            db.session.rollback()
            return jsonify({'error': f'Gagal memperbarui data: {e}'}), 500

    elif requester_role == 'admin':
        try:
            schema = AdminUserUpdateSchema(unknown=EXCLUDE)
            payload = schema.load(data or {})
        except ValidationError as err:
            return jsonify({'error': 'Validation failed', 'detail': err.messages}), 400

        new_role = role_canonical
        new_position = position_canonical
        new_generation = payload.get('generation')

        if user.role == 'superuser':
            return jsonify({'error': 'Admin tidak dapat mengubah data milik superuser.'}), 403

        if new_role is not None:
            if new_role == 'superuser':
                return jsonify({'error': 'Admin tidak dapat menetapkan role superuser.'}), 403
            user.role = new_role

        if new_position is not None:
            user.position = new_position

        if new_generation is not None:
            user.generation = new_generation

        if new_role is None and new_position is None and new_generation is None:
            return jsonify({'error': 'Tidak ada perubahan yang diajukan. Kirim "role", "position", atau "generation".'}), 400

        try:
            db.session.commit()
            return jsonify({'message': f'Data user {user.username} berhasil diperbarui.'}), 200
        except Exception as e:
            db.session.rollback()
            return jsonify({'error': f'Gagal memperbarui data: {e}'}), 500

    else:
        return jsonify({'error': 'Akses ditolak.'}), 403

def set_pelamar_retention_controller():
    data = request.get_json()
    if not data:
        return jsonify({'error': 'No input data provided'}), 400
    schema = PelamarRetentionSchema()
    errors = schema.validate(data)
    if errors:
        return jsonify({'error': 'Validation failed', 'detail': errors}), 400
    days = data.get('days')
    try:
        AppSetting.set('pelamar_retention_days', int(days))
        db.session.commit()
        return jsonify({'message': 'Retention days updated', 'days': int(days)}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Gagal mengubah retention: {e}'}), 500

def set_default_generation_controller():
    data = request.get_json()
    if not data:
        return jsonify({'error': 'No input data provided'}), 400
    schema = DefaultGenerationSchema()
    errors = schema.validate(data)
    if errors:
        return jsonify({'error': 'Validation failed', 'detail': errors}), 400

    generation = int(data.get('generation'))

    try:
        AppSetting.set('default_generation', generation)
        db.session.commit()
        return jsonify({'message': 'Default generation updated', 'generation': generation}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Gagal mengubah default generation: {e}'}), 500

def get_default_generation_controller():
    value = AppSetting.get('default_generation')
    return jsonify({'generation': value}), 200

def get_pelamar_retention_controller():
    value = AppSetting.get('pelamar_retention_days', default='30')
    return jsonify({'days': int(value)})

def cleanup_rejected_pelamar_controller():
    try:
        days = int(AppSetting.get('pelamar_retention_days', default='30'))
        cutoff = datetime.utcnow() - timedelta(days=days)
        to_delete = Pelamar.query.filter(
            Pelamar.status == 'rejected',
            Pelamar.created_at <= cutoff
        ).all()
        for p in to_delete:
            db.session.delete(p)
        db.session.commit()
        return jsonify({'message': 'Cleanup done', 'deleted': len(to_delete)}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Gagal cleanup: {e}'}), 500

def get_user_by_id_admin_controller(user_id):
    try:
        if request.method != 'GET':
            return jsonify({"message": "Method Not Allowed"}), 405

        user = User.query.options(joinedload(User.sosmed)).get(user_id)
        if not user:
            return jsonify({"message": f"User dengan ID {user_id} tidak ditemukan"}), 404

        data = UserDetailSchema().dump(user)
        return jsonify({
            "message": "Data user berhasil diambil",
            "data": data,
        }), 200

    except Exception as e:
        return jsonify({"message": f"Terjadi kesalahan server: {str(e)}"}), 500


def get_pelamar_detail_controller(id_pelamar, id_hash=None):
    try:
        if request.method != 'GET':
            return jsonify({"message": "Method Not Allowed"}), 405

        pelamar = Pelamar.query.get(id_pelamar)
        if not pelamar:
            return jsonify({"message": f"Pelamar dengan ID {id_pelamar} tidak ditemukan"}), 404

        data = PelamarListSchema().dump(pelamar)

        # build CV URL (use API_BASE_URL if configured)
        if id_hash:
            api_base = (current_app.config.get('API_BASE_URL') or '').rstrip('/')
            if api_base:
                cv_url = f"{api_base}/admin/pelamar/{id_hash}/cv"
            else:
                cv_url = f"/admin/pelamar/{id_hash}/cv"
            data['cv_url'] = cv_url

        return jsonify({
            "message": "Data pelamar berhasil diambil",
            "data": data,
        }), 200

    except Exception as e:
        return jsonify({"message": f"Terjadi kesalahan server: {str(e)}"}), 500


def get_pelamar_cv_controller(id_pelamar):
    try:
        pelamar = Pelamar.query.get(id_pelamar)
        if not pelamar or not getattr(pelamar, 'cv_file', None):
            return jsonify({"message": "CV tidak ditemukan"}), 404

        filename = pelamar.cv_file
        # static uploads path: <app>.static_folder/uploads/cv/<filename>
        cv_path = os.path.join(current_app.static_folder, 'uploads', 'cv', filename)

        if not os.path.exists(cv_path):
            return jsonify({"message": "File CV tidak ditemukan di server"}), 404

        return send_file(cv_path, mimetype='application/pdf', as_attachment=False)
    except Exception as e:
        return jsonify({"message": f"Terjadi kesalahan server: {str(e)}"}), 500


def create_user_display_controller(user_id):
    saved_files = []
    try:
        if request.method != 'POST':
            return jsonify({"message": "Permintaan tidak dapat diproses"}), 405

        user = User.query.get(user_id)
        if not user:
            return jsonify({"message": "Permintaan tidak dapat diproses"}), 404

        if isinstance(user.display_url, str) and user.display_url:
            return jsonify({"message": "Permintaan tidak dapat diproses"}), 409

        display_file = request.files.get('display')
        if not display_file or not getattr(display_file, 'filename', ''):
            return jsonify({"message": "Permintaan tidak valid"}), 400

        filename_raw = secure_filename(display_file.filename)
        _, ext = os.path.splitext(filename_raw)
        ext = ext.lower()
        allowed_ext = {'.png', '.jpg', '.jpeg', '.gif', '.webp'}
        if ext not in allowed_ext:
            return jsonify({"message": "Permintaan tidak valid"}), 400

        abs_path, _url_path, filename = _save_upload('display', str(user.id), display_file)
        saved_files.append(abs_path)
        user.display_url = filename
        db.session.commit()
        return jsonify({
            "message": "Permintaan berhasil diproses",
            "data": UserDetailSchema().dump(user)
        }), 201

    except Exception as e:
        delete_files(saved_files)
        db.session.rollback()
        return jsonify({"message": "Terjadi kesalahan server"}), 500


def update_user_display_controller(user_id):
    saved_files = []
    old_files_to_delete = []
    try:
        if request.method != 'PUT':
            return jsonify({"message": "Permintaan tidak dapat diproses"}), 405

        user = User.query.get(user_id)
        if not user:
            return jsonify({"message": "Permintaan tidak dapat diproses"}), 404

        display_file = request.files.get('display')
        if not display_file or not getattr(display_file, 'filename', ''):
            return jsonify({"message": "Permintaan tidak valid"}), 400

        filename_raw = secure_filename(display_file.filename)
        _, ext = os.path.splitext(filename_raw)
        ext = ext.lower()
        allowed_ext = {'.png', '.jpg', '.jpeg', '.gif', '.webp'}
        if ext not in allowed_ext:
            return jsonify({"message": "Permintaan tidak valid"}), 400

        abs_path, _url_path, filename = _save_upload('display', str(user.id), display_file)
        saved_files.append(abs_path)

        old_display = getattr(user, 'display_url', None)
        if isinstance(old_display, str) and old_display:
            old_basename = os.path.basename(old_display) if old_display.startswith('/static/uploads/display/') else old_display
            old_abs = _resolve_static_abs(f"/static/uploads/display/{old_basename}")
            if old_abs:
                old_files_to_delete.append(old_abs)

        user.display_url = filename
        db.session.commit()
        delete_files(old_files_to_delete)
        return jsonify({
            "message": "Permintaan berhasil diproses",
            "data": UserDetailSchema().dump(user)
        }), 200

    except Exception as e:
        delete_files(saved_files)
        db.session.rollback()
        return jsonify({"message": "Terjadi kesalahan server"}), 500


def delete_user_display_controller(user_id):
    old_files_to_delete = []
    try:
        if request.method != 'DELETE':
            return jsonify({"message": "Permintaan tidak dapat diproses"}), 405

        user = User.query.get(user_id)
        if not user:
            return jsonify({"message": "Permintaan tidak dapat diproses"}), 404

        old_display = getattr(user, 'display_url', None)
        if not isinstance(old_display, str) or not old_display:
            return jsonify({"message": "Permintaan tidak dapat diproses"}), 404

        old_basename = os.path.basename(old_display) if old_display.startswith('/static/uploads/display/') else old_display
        old_abs = _resolve_static_abs(f"/static/uploads/display/{old_basename}")
        if old_abs:
            old_files_to_delete.append(old_abs)

        user.display_url = None
        db.session.commit()
        delete_files(old_files_to_delete)
        return jsonify({
            "message": "Permintaan berhasil diproses",
            "data": UserDetailSchema().dump(user)
        }), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({"message": "Terjadi kesalahan server"}), 500
