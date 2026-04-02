from flask import jsonify, request
from app.extensions import db
from app.models.kick_model import KickRequest
from app.models.user_model import User
from app.schemas.kick_schema import KickRequestSchema, KickCreateSchema, KickRequestListSchema
from flask_jwt_extended import get_jwt, get_jwt_identity
from marshmallow import ValidationError
from datetime import datetime
import json
from app.utils.id_hash import encode_id
from app.utils.kick_utils import get_position_flags, can_vote, finalize_kick_decision


def create_kick_request_controller(user_id):
    data = request.get_json() or {}
    schema = KickCreateSchema()
    try:
        payload = schema.load(data or {})
    except ValidationError as err:
        return jsonify({'error': 'Validation failed', 'detail': err.messages}), 400

    reason = payload.get('reason')

    # simple existence checks
    target = User.query.get(user_id)
    if not target:
        return jsonify({'error': 'User tujuan tidak ditemukan.'}), 404

    # Kick is for organization-level removal. Do not allow kicking top-level admins.
    if getattr(target, 'role', None) in ('superuser',):
        return jsonify({'error': 'Tidak diperbolehkan membuat kick request terhadap akun superuser.'}), 403

    claims = get_jwt()
    if claims.get('role') == 'superuser':
        return jsonify({'error': 'Superuser tidak diperkenankan membuat kick request.'}), 403

    # Prevent self-kick
    requester = get_jwt_identity()
    # Ensure requester is a numeric user id (superuser identity is non-numeric and not allowed to create requests)
    try:
        requester_int = int(requester)
    except (TypeError, ValueError):
        return jsonify({'error': 'Hanya pengguna terdaftar dapat membuat kick request.'}), 403

    if str(requester_int) == str(user_id) or requester_int == user_id:
        return jsonify({'error': 'Tidak dapat membuat kick request untuk diri sendiri.'}), 400

    # Prevent duplicate pending request for same user
    existing = KickRequest.query.filter_by(user_id=user_id, status='pending').first()
    if existing:
        return jsonify({
            'error': 'Sudah ada kick request pending untuk user ini.',
            'user_id': user_id,
            'existing_request_id': existing.id
        }), 409

    kr = KickRequest(
        user_id=user_id,
        requested_by=requester_int,
        approval_count=0,
        approved_by='[]',
        reject_count=0,
        rejected_by='[]',
        reason=reason,
        status='pending',
        created_at=datetime.utcnow()
    )
    db.session.add(kr)
    try:
        db.session.commit()
        return jsonify({'message': 'Kick request berhasil dibuat.', 'id': kr.id, 'hashed_id': encode_id(kr.id)}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Gagal membuat kick request: {e}'}), 500

def list_pending_kick_requests_controller():
    qs = KickRequest.query.filter_by(status='pending').order_by(KickRequest.created_at.desc()).all()
    schema = KickRequestListSchema()
    out = []
    for kr in qs:
        user = User.query.get(kr.user_id)
        # Ensure requested_by is numeric before serializing (tolerate legacy/malformed rows)
        try:
            if isinstance(kr.requested_by, str) and kr.requested_by.isdigit():
                kr.requested_by = int(kr.requested_by)
            elif not isinstance(kr.requested_by, int):
                # Non-numeric identity (e.g., 'Superuser') -> normalize to None to avoid serialization error
                kr.requested_by = None

            data = schema.dump(kr)
        except Exception:
            # Last resort: remove/normalize problematic field and retry
            kr.requested_by = None
            data = schema.dump(kr)
        try:
            rejected_usernames = json.loads(kr.rejected_by or '[]')
        except Exception:
            rejected_usernames = []
        mentor_rejected = False
        koordinator_rejected = False
        co_coordinator_rejected = False
        mentor_approved = False
        koordinator_approved = False
        co_coordinator_approved = False
        try:
            approved_usernames = json.loads(kr.approved_by or '[]')
        except Exception:
            approved_usernames = []
        if rejected_usernames:
            rejected_users = User.query.filter(User.username.in_(rejected_usernames)).all()
            for rejected_user in rejected_users:
                position = (rejected_user.position or '').strip()
                if position == 'Mentor':
                    mentor_rejected = True
                elif position == 'Coordinator':
                    koordinator_rejected = True
                elif position == 'Co-coordinator':
                    co_coordinator_rejected = True
        if approved_usernames:
            approved_users = User.query.filter(User.username.in_(approved_usernames)).all()
            for approved_user in approved_users:
                position = (approved_user.position or '').strip()
                if position == 'Mentor':
                    mentor_approved = True
                elif position == 'Coordinator':
                    koordinator_approved = True
                elif position == 'Co-coordinator':
                    co_coordinator_approved = True
        data['user_name'] = user.name if user else None
        data['user_username'] = user.username if user else None
        data['avatar_url'] = user.avatar_url if user else None
        data['mentor_approved'] = mentor_approved
        data['koordinator_approved'] = koordinator_approved
        data['co_coordinator_approved'] = co_coordinator_approved
        data['mentor_rejected'] = mentor_rejected
        data['koordinator_rejected'] = koordinator_rejected
        data['co_coordinator_rejected'] = co_coordinator_rejected
        # include hashed id for front-end usage (routes expect id hash)
        try:
            data['hashed_id'] = encode_id(kr.id)
        except Exception:
            data['hashed_id'] = None
        out.append(data)
    return jsonify(out)

def approve_kick_request_controller(request_id):
    claims = get_jwt()
    approver_id = get_jwt_identity()
    role = claims.get('role')
    position = claims.get('position')

    # Get approver username
    approver = User.query.get(approver_id)
    if not approver:
        return jsonify({'error': 'Approver tidak ditemukan.'}), 404
    approver_username = approver.username

    kr = KickRequest.query.get_or_404(request_id)
    if kr.status in ('approved', 'rejected'):
        return jsonify({'message': 'Request sudah memiliki keputusan.'}), 400

    # Check if this username has already approved
    approved_by = json.loads(kr.approved_by or '[]')
    rejected_by = json.loads(kr.rejected_by or '[]')
    if approver_username in approved_by or approver_username in rejected_by:
        return jsonify({'error': 'Anda sudah memberikan suara pada request ini.'}), 400

    flags = get_position_flags(position)
    if not can_vote(role, flags):
        return jsonify({'error': 'Akses ditolak. Butuh role admin/co-coordinator atau posisi koordinator/mentor/co-coordinator.'}), 403

    approved_by.append(approver_username)
    kr.approved_by = json.dumps(approved_by)
    kr.approval_count = len(approved_by)

    try:
        return finalize_kick_decision(kr, 'approve')
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Gagal memproses approval: {e}'}), 500

def reject_kick_request_controller(request_id):
    claims = get_jwt()
    approver_id = get_jwt_identity()
    role = claims.get('role')
    position = claims.get('position')

    approver = User.query.get(approver_id)
    if not approver:
        return jsonify({'error': 'Approver tidak ditemukan.'}), 404
    approver_username = approver.username

    kr = KickRequest.query.get_or_404(request_id)
    if kr.status in ('approved', 'rejected'):
        return jsonify({'message': 'Request sudah memiliki keputusan.'}), 400

    approved_by = json.loads(kr.approved_by or '[]')
    rejected_by = json.loads(kr.rejected_by or '[]')
    if approver_username in approved_by or approver_username in rejected_by:
        return jsonify({'error': 'Anda sudah memberikan suara pada request ini.'}), 400

    flags = get_position_flags(position)
    if not can_vote(role, flags):
        return jsonify({'error': 'Akses ditolak. Butuh role admin/co-coordinator atau posisi koordinator/mentor/co-coordinator.'}), 403

    rejected_by.append(approver_username)
    kr.rejected_by = json.dumps(rejected_by)
    kr.reject_count = len(rejected_by)

    try:
        return finalize_kick_decision(kr, 'reject')
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Gagal memproses reject: {e}'}), 500
