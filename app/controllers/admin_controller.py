from flask import jsonify, request, abort
from app.models.user_model import User
from app.models.project_model import Project
from app.models.pelamar_model import Pelamar
from app.models.content_model import ContentModel
from app.extensions import db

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
        role='member',
    )
    db.session.add(user)
    pelamar.status = 'accepted'
    try:
        db.session.commit()
        return jsonify({'message': 'Pendaftar berhasil diterima.'}), 200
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
    
#dashboard admin
def admin_dashboard_controller():
    total_members = User.query.filter(User.role != 'superadmin').count()
    total_projects = Project.query.count()
    ongoing_projects = Project.query.filter_by(status='Sedang Berjalan').count()
    completed_projects = Project.query.filter_by(status='Selesai').count()
    recent_projects = Project.query.order_by(Project.created_at.desc()).limit(5).all()
    recent_members = User.query.filter(User.role != 'superadmin').order_by(User.id.desc()).limit(5).all()
    return jsonify({
        'total_members': total_members,
        'total_projects': total_projects,
        'ongoing_projects': ongoing_projects,
        'completed_projects': completed_projects,
        'recent_projects': [
            {
                'id': p.id,
                'name': p.name,
                'status': p.status,
                'created_at': p.created_at.isoformat() if p.created_at else None
            } for p in recent_projects
        ],
        'recent_members': [
            {
                'id': m.id,
                'name': m.name,
                'username': m.username,
                'role': m.role
            } for m in recent_members
        ]
    })

def manage_projects_controller():
    projects = Project.query.order_by(Project.id.desc()).all()
    return jsonify([
        {
            'id': p.id,
            'name': p.name,
            'status': p.status,
            'description': p.description,
            'created_by': p.created_by,
            'created_at': p.created_at.isoformat() if p.created_at else None,
            'members': [m.id for m in p.members]
        } for p in projects
    ])

def create_project_controller():
    data = request.get_json()
    if not data or 'name' not in data:
        abort(400, 'Nama proyek wajib diisi.')
    try:
        new_project = Project(
            name=data['name'],
            description=data.get('description', ''),
            status=data.get('status', 'Perencanaan'),
            created_by=data.get('created_by')
        )
        db.session.add(new_project)
        db.session.flush()
        for member_id in data.get('members', []):
            member = User.query.get(int(member_id))
            if member:
                new_project.members.append(member)
        db.session.commit()
        return jsonify({'message': 'Proyek berhasil ditambahkan!', 'project_id': new_project.id}), 201
    except Exception as e:
        db.session.rollback()
        abort(500, f'Terjadi kesalahan saat menambahkan proyek: {e}')

def edit_project_controller(project_id):
    project = Project.query.options(db.joinedload(Project.members)).get_or_404(project_id)
    data = request.get_json()
    if not data:
        abort(400, 'Data tidak ditemukan.')
    try:
        # --- PERBAIKAN TYPO ADA DI SINI ---
        if 'name' in data:
            project.name = data['name'] # Sebelumnya 'project.nam'
        if 'description' in data:
            project.description = data['description']
        if 'status' in data:
            project.status = data['status']
        if 'members' in data:
            project.members.clear()
            for member_id in data['members']:
                member = User.query.get(int(member_id))
                if member:
                    project.members.append(member)
        db.session.commit()
        return jsonify({'message': 'Proyek berhasil diperbarui!'})
    except Exception as e:
        db.session.rollback()
        abort(500, f'Terjadi kesalahan saat memperbarui proyek: {e}')

def delete_project_controller(project_id):
    project = Project.query.options(db.joinedload(Project.members)).get_or_404(project_id)
    try:
        db.session.delete(project)
        db.session.commit()
        return jsonify({'message': 'Proyek berhasil dihapus!'})
    except Exception as e:
        db.session.rollback()
        abort(500, f'Terjadi kesalahan saat menghapus proyek: {e}')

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

# Fungsi baru untuk fitur "About Us"
def update_about_us_content(section_key):
    try:
        data = request.get_json()
        if not data or 'content_value' not in data:
            return jsonify({"success": False, "message": "Payload tidak valid atau field 'content_value' tidak ada."}), 400

        content = ContentModel.query.filter_by(section_key=section_key).first()
        if not content:
            return jsonify({"success": False, "message": f"Konten dengan kunci '{section_key}' tidak ditemukan"}), 404

        content.content_value = data['content_value']
        db.session.commit()
        return jsonify({"success": True, "message": f"Konten untuk '{section_key}' berhasil diperbarui"}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({"success": False, "message": str(e)}), 500
