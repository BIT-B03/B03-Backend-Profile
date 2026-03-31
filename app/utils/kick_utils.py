from flask import jsonify
import json
from app.extensions import db
from app.models.user_model import User


def get_position_flags(position):
    position_raw = (position or '').strip()
    return {
        'is_mentor': position_raw == 'Mentor',
        'is_koordinator': position_raw == 'Coordinator',
        'is_co_koordinator': position_raw == 'Co-coordinator',
    }


def can_vote(role, flags):
    is_coordinator_role = role in ('coordinator', 'co-coordinator')
    return (
        flags['is_mentor']
        or flags['is_koordinator']
        or flags['is_co_koordinator']
        or is_coordinator_role
        or role == 'admin'
    )


def apply_vote_flags(kr, role, flags):
    changed = False
    if flags['is_mentor'] and not kr.mentor_approved:
        kr.mentor_approved = True
        changed = True
    if (flags['is_koordinator'] or role in ('coordinator', 'co-coordinator')) and not kr.koordinator_approved:
        kr.koordinator_approved = True
        changed = True
    if (flags['is_co_koordinator'] or role == 'co-coordinator') and not kr.co_coordinator_approved:
        kr.co_coordinator_approved = True
        changed = True
    return changed


def _count_votes(value):
    try:
        items = json.loads(value or '[]')
    except Exception:
        items = []
    return len(items)


def finalize_kick_decision(kr, vote_type):
    approved_count = _count_votes(kr.approved_by)
    reject_count = _count_votes(kr.rejected_by)
    total_votes = approved_count + reject_count

    if total_votes < 3:
        db.session.commit()
        if vote_type == 'approve':
            return jsonify({'message': 'Approval dicatat. Menunggu total 3 vote.'}), 200
        return jsonify({'message': 'Reject dicatat. Menunggu total 3 vote.'}), 200

    if approved_count >= 2:
        target = User.query.get(kr.user_id)
        if not target:
            kr.status = 'approved'
            db.session.commit()
            return jsonify({'message': 'User tidak ditemukan, request tetap ditandai approved.'}), 200

        if getattr(target, 'role', None) in ('superuser',):
            kr.status = 'rejected'
            db.session.commit()
            return jsonify({'error': 'Tidak diperbolehkan mengeluarkan pengguna dengan hak admin tertinggi.'}), 403

        from app.models.contributors_model import Contributor
        from app.models.sosmed_model import Sosmed

        Contributor.query.filter_by(user_id=target.id).delete()
        Sosmed.query.filter_by(user_id=target.id).delete()
        db.session.delete(target)
        kr.status = 'approved'
        db.session.commit()
        return jsonify({'message': f'User {target.username} berhasil dikeluarkan dari organisasi.'}), 200

    if reject_count >= 2:
        kr.status = 'rejected'
        db.session.commit()
        return jsonify({'message': 'Kick request ditolak. Member dipertahankan.'}), 200

    db.session.commit()
    return jsonify({'message': 'Voting tidak memenuhi syarat keputusan.'}), 200
