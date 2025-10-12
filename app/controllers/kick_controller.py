from flask import request, jsonify
from app.extensions import db
from app.models.kick_request_model import KickRequest
from flask_jwt_extended import get_jwt_identity

# ---------------------- CREATE KICK REQUEST ----------------------
def create_kick_request_controller():
    data = request.get_json()
    project_id = data.get("project_id")
    user_id = data.get("user_id")  # member yang mau di-kick

    if not project_id or not user_id:
        return jsonify({"error": "project_id and user_id are required"}), 400

    current_user = get_jwt_identity()

    new_request = KickRequest(
        project_id=project_id,
        user_id=user_id,
        requested_by=current_user["id"],
        status="pending"
    )
    db.session.add(new_request)
    db.session.commit()

    return jsonify({
        "message": "Kick request created",
        "request_id": new_request.id,
        "status": new_request.status
    }), 201


# ---------------------- APPROVE KICK REQUEST ----------------------
def approve_kick_request_controller(request_id):
    current_user = get_jwt_identity()
    role = current_user["role"]  # role user diambil dari JWT

    kick_request = KickRequest.query.get_or_404(request_id)

    if role == "pembimbing":
        kick_request.pembimbing_approved = True
    elif role == "koordinator":
        kick_request.koordinator_approved = True
    else:
        return jsonify({"error": "Unauthorized, only pembimbing or koordinator can approve"}), 403

    # Jika keduanya approve, ubah status jadi approved
    if kick_request.pembimbing_approved and kick_request.koordinator_approved:
        kick_request.status = "approved"
        # TODO: logika hapus member dari project bisa ditambahkan di sini

    db.session.commit()

    return jsonify({
        "message": "Approval updated",
        "request_id": kick_request.id,
        "status": kick_request.status,
        "pembimbing_approved": kick_request.pembimbing_approved,
        "koordinator_approved": kick_request.koordinator_approved
    }), 200


# ---------------------- LIST ALL KICK REQUEST ----------------------
def list_kick_requests_controller():
    requests = KickRequest.query.all()
    result = [
        {
            "id": r.id,
            "project_id": r.project_id,
            "user_id": r.user_id,
            "requested_by": r.requested_by,
            "status": r.status,
            "pembimbing_approved": r.pembimbing_approved,
            "koordinator_approved": r.koordinator_approved,
            "created_at": r.created_at.isoformat()
        }
        for r in requests
    ]
    return jsonify(result), 200
