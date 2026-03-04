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
        mentor_approved=False,
        koordinator_approved=False,
        koordinator_approval_count=0,
        approved_by='[]',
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
        data['user_name'] = user.name if user else None
        data['user_username'] = user.username if user else None
        data['avatar_url'] = user.avatar_url if user else None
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
    if kr.status == 'approved':
        return jsonify({'message': 'Request sudah disetujui.'}), 400

    # Check if this username has already approved
    approved_by = json.loads(kr.approved_by or '[]')
    if approver_username in approved_by:
        return jsonify({'error': 'Anda sudah menyetujui request ini.'}), 400

    set_mentor = False
    set_koordinator = False

    pos = (position or '').strip().lower()
    if role == 'superuser' or 'mentor' in pos:
        set_mentor = True
    if role in ('admin', 'superuser') or 'koordinator' in pos or 'coordinator' in pos:
        set_koordinator = True

    if not (set_mentor or set_koordinator):
        return jsonify({'error': 'Akses ditolak. Butuh role admin/superuser atau posisi koordinator/mentor untuk menyetujui.'}), 403

    # Apply the approval(s)
    changed = False
    if set_mentor and not kr.mentor_approved:
        kr.mentor_approved = True
        changed = True
    if set_koordinator and kr.koordinator_approval_count < 2:
        kr.koordinator_approval_count += 1
        if kr.koordinator_approval_count >= 2:
            kr.koordinator_approved = True
        changed = True

    if changed:
        approved_by.append(approver_username)
        kr.approved_by = json.dumps(approved_by)

    if not changed:
        return jsonify({'message': 'Tidak ada perubahan approval (mungkin sudah disetujui oleh Anda).'}), 200

    try:
        if kr.mentor_approved and kr.koordinator_approval_count >= 2:
            target = User.query.get(kr.user_id)
            if not target:
                kr.status = 'approved'
                db.session.commit()
                return jsonify({'message': 'User tidak ditemukan, request tetap ditandai approved.'}), 200

            # Do not allow deleting top-level superuser accounts
            if getattr(target, 'role', None) in ('superuser',):
                kr.status = 'rejected'
                db.session.commit()
                return jsonify({'error': 'Tidak diperbolehkan mengeluarkan pengguna dengan hak admin tertinggi.'}), 403

            # remove related rows: contributors, sosmed, then user
            from app.models.contributors_model import Contributor
            from app.models.sosmed_model import Sosmed

            Contributor.query.filter_by(user_id=target.id).delete()
            Sosmed.query.filter_by(user_id=target.id).delete()
            db.session.delete(target)
            kr.status = 'approved'
            db.session.commit()
            return jsonify({'message': f'User {target.username} berhasil dikeluarkan dari organisasi.'}), 200

        db.session.commit()
        return jsonify({'message': 'Approval dicatat.'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Gagal memproses approval: {e}'}), 500
