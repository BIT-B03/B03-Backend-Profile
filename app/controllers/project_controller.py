from flask import jsonify, request
from app.models.project_model import Project
from app.models.user_model import User
from app.models.contributors_model import Contributor
from app.extensions import db
from sqlalchemy.orm import joinedload


# [CREATE] New Project
def create_project_controller():
    try:
        if request.method != 'POST':
            return jsonify({"message": "Method Not Allowed"}), 405

        data = request.get_json()
        if not data or 'title' not in data:
            return jsonify({"message": "Judul proyek wajib diisi."}), 400
        if not data.get('created_by'):
            return jsonify({"message": "Project harus memiliki user pembuat."}), 400

        # validator creator check
        user = User.query.get(data['created_by'])
        if not user:
            return jsonify({"message": f"User dengan id {data['created_by']} tidak ditemukan"}), 404

        # contributor check
        contributors = data.get('contributors')
        if not contributors or len(contributors) == 0:
            return jsonify({"message": "Project harus memiliki minimal 1 kontributor."}), 400

        new_project = Project(
            title=data['title'],
            description=data.get('description', ''),
            short_description=data.get('short_description'),
            preview=data.get('preview'),
            status=data.get('status', 'on_progress'),
            created_by=data['created_by']
        )
        db.session.add(new_project)
        db.session.flush()

        for user_id in contributors:
            contributor_user = User.query.get(user_id)
            if not contributor_user:
                db.session.rollback()
                return jsonify({"message": f"User dengan id {user_id} tidak ditemukan sebagai kontributor"}), 404
            contributor = Contributor(project_id=new_project.id, user_id=int(user_id))
            db.session.add(contributor)

        db.session.commit()
        return jsonify({
            "message": "Proyek berhasil ditambahkan!",
            "project_id": new_project.id
        }), 201

    except Exception as e:
        db.session.rollback()
        return jsonify({"message": f"Terjadi kesalahan server: {str(e)}"}), 500


# [READ] All Projects
def manage_projects_controller():
    try:
        if request.method != 'GET':
            return jsonify({"message": "Method Not Allowed"}), 405

        projects = Project.query.options(
            joinedload(Project.contributors).joinedload(Contributor.user)
        ).order_by(Project.id.desc()).all()

        if not projects:
            return jsonify({"message": "Tidak ada data proyek yang ditemukan"}), 404

        return jsonify({
            "message": "Data proyek berhasil diambil",
            "count": len(projects),
            "data": [
                {
                    'id': p.id,
                    'title': p.title,
                    'status': p.status,
                    'description': p.description,
                    'short_description': p.short_description,
                    'preview': p.preview,
                    'created_by': p.created_by,
                    'created_at': p.created_at.isoformat() if p.created_at else None,
                    'contributors': [
                        {
                            'id': c.user.id,
                            'name': c.user.name,
                            'avatar_url': c.user.avatar_url
                        } for c in p.contributors if c.user
                    ]
                } for p in projects
            ]
        }), 200

    except Exception as e:
        return jsonify({"message": f"Terjadi kesalahan server: {str(e)}"}), 500


# [READ] Project by ID
def get_project_by_id_controller(project_id):
    try:
        if request.method != 'GET':
            return jsonify({"message": "Method Not Allowed"}), 405

        project = Project.query.options(
            joinedload(Project.contributors).joinedload(Contributor.user)
        ).get(project_id)

        if not project:
            return jsonify({"message": f"Proyek dengan ID {project_id} tidak ditemukan"}), 404

        return jsonify({
            "message": "Data proyek berhasil diambil",
            "data": {
                'id': project.id,
                'title': project.title,
                'status': project.status,
                'description': project.description,
                'short_description': project.short_description,
                'preview': project.preview,
                'created_by': project.created_by,
                'created_at': project.created_at.isoformat() if project.created_at else None,
                'contributors': [
                    {
                        'id': c.user.id,
                        'name': c.user.name,
                        'avatar_url': c.user.avatar_url
                    } for c in project.contributors if c.user
                ]
            }
        }), 200

    except Exception as e:
        return jsonify({"message": f"Terjadi kesalahan server: {str(e)}"}), 500


# [EDIT] Project by ID
def edit_project_controller(project_id):
    try:
        if request.method != 'PUT' and request.method != 'PATCH':
            return jsonify({"message": "Method Not Allowed"}), 405

        project = Project.query.options(joinedload(Project.contributors)).get(project_id)
        if not project:
            return jsonify({"message": f"Proyek dengan ID {project_id} tidak ditemukan"}), 404

        data = request.get_json()
        if not data:
            return jsonify({"message": "Data tidak ditemukan"}), 400

        if 'title' in data:
            project.title = data['title']
        if 'description' in data:
            project.description = data['description']
        if 'short_description' in data:
            project.short_description = data['short_description']
        if 'preview' in data:
            project.preview = data['preview']
        if 'status' in data:
            project.status = data['status']

        # validator creator check
        if 'created_by' in data:
            creator = User.query.get(data['created_by'])
            if not creator:
                return jsonify({"message": f"User dengan id {data['created_by']} tidak ditemukan sebagai pembuat"}), 404
            project.created_by = data['created_by']

        # contributors update
        if 'contributors' in data:
            if not data['contributors'] or len(data['contributors']) == 0:
                return jsonify({"message": "Project harus memiliki minimal 1 kontributor"}), 400

            Contributor.query.filter_by(project_id=project.id).delete()

            for user_id in data['contributors']:
                contributor_user = User.query.get(user_id)
                if not contributor_user:
                    db.session.rollback()
                    return jsonify({"message": f"User dengan id {user_id} tidak ditemukan sebagai kontributor"}), 404
                contributor = Contributor(project_id=project.id, user_id=int(user_id))
                db.session.add(contributor)

        db.session.commit()
        return jsonify({"message": "Proyek berhasil diperbarui!"}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({"message": f"Terjadi kesalahan server: {str(e)}"}), 500

# [DELETE] Project by ID
def delete_project_controller(project_id):
    try:
        if request.method != 'DELETE':
            return jsonify({"message": "Method Not Allowed"}), 405

        project = Project.query.options(joinedload(Project.contributors)).get(project_id)
        if not project:
            return jsonify({"message": f"Proyek dengan ID {project_id} tidak ditemukan"}), 404

        db.session.delete(project)
        db.session.commit()
        return jsonify({"message": "Proyek berhasil dihapus!"}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({"message": f"Terjadi kesalahan server: {str(e)}"}), 500