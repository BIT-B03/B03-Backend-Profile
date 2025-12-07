from flask import request, jsonify
from app.extensions import db
from app.models.kick_request_model import KickRequest
from flask_jwt_extended import get_jwt_identity
from app.schemas.kick_schema import (
    KickRequestSchema,
    KickRequestCreateResponseSchema,
    KickRequestApproveResponseSchema,
    KickRequestListResponseSchema,
)

def create_kick_request_controller():
    data = request.get_json()
    project_id = data.get("project_id")
    user_id = data.get("user_id")

    if not project_id or not user_id:
        return jsonify({"error": "project_id and user_id are required"}), 400

    current_user = get_jwt_identity()

    existing_request = KickRequest.query.filter_by(
        project_id=project_id,
        user_id=user_id,
        status="pending"
    ).first()
    if existing_request:
        return jsonify({"error": "Kick request for this member already exists"}), 400

    try:
        new_request = KickRequest(
            project_id=project_id,
            user_id=user_id,
            requested_by=current_user["id"],
            status="pending"
        )
        db.session.add(new_request)
        db.session.commit()

        payload = {
            "message": "Kick request created successfully",
            "request_id": new_request.id,
            "status": new_request.status,
        }
        data = KickRequestCreateResponseSchema().dump(payload)
        return jsonify(data), 201

    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500


def approve_kick_request_controller(request_id):
    current_user = get_jwt_identity()
    role = current_user.get("role", "")

    kick_request = KickRequest.query.get_or_404(request_id)

    if role == "pembimbing":
        kick_request.pembimbing_approved = True
    elif role == "koordinator":
        kick_request.koordinator_approved = True
    else:
        return jsonify({"error": "Unauthorized. Only pembimbing or koordinator can approve."}), 403

    if kick_request.pembimbing_approved and kick_request.koordinator_approved:
        kick_request.status = "approved"
    db.session.commit()

    payload = {
        "message": "Approval updated successfully",
        "request_id": kick_request.id,
        "status": kick_request.status,
        "pembimbing_approved": kick_request.pembimbing_approved,
        "koordinator_approved": kick_request.koordinator_approved,
    }
    data = KickRequestApproveResponseSchema().dump(payload)
    return jsonify(data), 200


def list_kick_requests_controller():
    requests = KickRequest.query.order_by(KickRequest.created_at.desc()).all()
    requests_dump = KickRequestSchema(many=True).dump(requests)
    payload = {
        "count": len(requests_dump),
        "requests": requests_dump,
    }
    data = KickRequestListResponseSchema().dump(payload)
    return jsonify(data), 200
