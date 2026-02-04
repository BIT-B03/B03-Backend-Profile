from flask import current_app, jsonify, request
import os
from app.models.project_model import Project
from app.models.user_model import User
from app.models.contributors_model import Contributor
from app.extensions import db
from sqlalchemy.orm import joinedload
from app.schemas.project_schema import ProjectListSchema, ProjectDetailSchema
from app.models.project_preview_model import ProjectPreview
from app.utils.id_hash import encode_id
from app.utils.file_ops import _normalize_contributors, _save_upload, delete_files, save_preview_files, resolve_thumbnail_abs, resolve_preview_abs, parse_request_data

def get_previews_dir():
    project_root = os.path.abspath(os.path.join(current_app.root_path, '..'))
    previews_folder = os.path.join(project_root, 'static', 'uploads', 'previews')
    os.makedirs(previews_folder, exist_ok=True)
    return previews_folder

def get_thumbnails_dir():
    project_root = os.path.abspath(os.path.join(current_app.root_path, '..'))
    thumbnails_folder = os.path.join(project_root, 'static', 'uploads', 'thumbnails')
    os.makedirs(thumbnails_folder, exist_ok=True)
    return thumbnails_folder

# [CREATE] New Project
def create_project_controller():
    try:
        if request.method != 'POST':
            return jsonify({"message": "Method Not Allowed"}), 405

        data = parse_request_data(request)

        saved_files = []

        if not data or 'title' not in data:
            return jsonify({"message": "Judul proyek wajib diisi."}), 400
        if not data.get('created_by'):
            return jsonify({"message": "Project harus memiliki user pembuat."}), 400

        user = User.query.get(data['created_by'])
        if not user:
            return jsonify({"message": f"User dengan id {data['created_by']} tidak ditemukan"}), 404

        contributors_raw = data.get('contributors')
        contributors = _normalize_contributors(contributors_raw)
        if contributors is None:
            return jsonify({"message": "Field 'contributors' harus berupa list atau string yang dapat diparse."}), 400

        if len(contributors) == 0:
            return jsonify({"message": "Project harus memiliki minimal 1 kontributor."}), 400

        new_project = Project(
            title=data['title'],
            description=data.get('description', ''),
            short_description=data.get('short_description'),
            thumbnail=(os.path.basename(data.get('thumbnail')) if data.get('thumbnail') else None),
            status=data.get('status', 'on_progress'),
            created_by=data['created_by']
        )
        db.session.add(new_project)
        db.session.flush()

        thumbnail_file = request.files.get('thumbnail')
        if thumbnail_file and getattr(thumbnail_file, 'filename', ''):
            thumb_path, _thumb_url, thumb_filename = _save_upload('thumbnails', new_project.id, thumbnail_file)
            saved_files.append(thumb_path)
            new_project.thumbnail = thumb_filename

        for user_id in contributors:
            try:
                uid = int(user_id)
            except Exception:
                delete_files(saved_files)
                db.session.rollback()
                return jsonify({"message": f"User dengan id {user_id} tidak valid sebagai kontributor"}), 404
            contributor_user = User.query.get(uid)
            if not contributor_user:
                delete_files(saved_files)
                db.session.rollback()
                return jsonify({"message": f"User dengan id {uid} tidak ditemukan sebagai kontributor"}), 404
            contributor = Contributor(project_id=new_project.id, user_id=uid)
            db.session.add(contributor)

        if 'previews' in data:
            delete_files(saved_files)
            db.session.rollback()
            return jsonify({"message": "Field 'previews' is not accepted. Use 'preview' (string or list) instead."}), 400

        legacy_preview = data.get('preview')
        if legacy_preview is not None:
            if isinstance(legacy_preview, list):
                for fname in legacy_preview:
                    pp = ProjectPreview(project_id=new_project.id, filename=fname)
                    db.session.add(pp)
            elif isinstance(legacy_preview, str):
                pp = ProjectPreview(project_id=new_project.id, filename=legacy_preview)
                db.session.add(pp)
            else:
                db.session.rollback()
                return jsonify({"message": "Field 'preview' must be a string or list of strings."}), 400

        preview_files = request.files.getlist('preview')
        if preview_files:
            saved_paths, filenames = save_preview_files(new_project.id, preview_files)
            saved_files.extend(saved_paths)
            for filename in filenames:
                db.session.add(ProjectPreview(project_id=new_project.id, filename=filename))

        db.session.commit()
        return jsonify({
            "message": "Proyek berhasil ditambahkan!",
            "hashed_id": encode_id(new_project.id)
        }), 201

    except Exception as e:
        delete_files(saved_files)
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

        schema = ProjectListSchema(many=True)
        data = schema.dump(projects)

        return jsonify({
            "message": "Data proyek berhasil diambil",
            "count": len(data),
            "data": data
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

        schema = ProjectDetailSchema()
        data = schema.dump(project)

        return jsonify({
            "message": "Data proyek berhasil diambil",
            "data": data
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

        saved_files = []
        old_files_to_delete = []

        data = parse_request_data(request)
        if not data:
            return jsonify({"message": "Data tidak ditemukan"}), 400

        if 'title' in data:
            project.title = data['title']
        if 'description' in data:
            project.description = data['description']
        if 'short_description' in data:
            project.short_description = data['short_description']
        if 'thumbnail' in data:
            incoming_thumb = data['thumbnail']
            if incoming_thumb:
                project.thumbnail = os.path.basename(incoming_thumb)
        
        if 'previews' in data:
            return jsonify({"message": "Field 'previews' is not accepted. Use 'preview' (string or list) instead."}), 400

        if 'preview' in data or request.files.getlist('preview'):
            existing = ProjectPreview.query.filter_by(project_id=project.id).all()
            old_files_to_delete.extend([
                p for p in (resolve_preview_abs(getattr(pp, 'filename', None)) for pp in existing)
                if p
            ])
            ProjectPreview.query.filter_by(project_id=project.id).delete()
            legacy_preview = data.get('preview')
            if legacy_preview is not None:
                if isinstance(legacy_preview, list):
                    for fname in legacy_preview:
                        pp = ProjectPreview(project_id=project.id, filename=fname)
                        db.session.add(pp)
                elif isinstance(legacy_preview, str):
                    pp = ProjectPreview(project_id=project.id, filename=legacy_preview)
                    db.session.add(pp)
                else:
                    return jsonify({"message": "Field 'preview' must be a string or list of strings."}), 400

            preview_files = request.files.getlist('preview')
            saved_paths, filenames = save_preview_files(project.id, preview_files)
            saved_files.extend(saved_paths)
            for filename in filenames:
                db.session.add(ProjectPreview(project_id=project.id, filename=filename))

        if 'status' in data:
            project.status = data['status']

        if 'created_by' in data:
            creator = User.query.get(data['created_by'])
            if not creator:
                return jsonify({"message": f"User dengan id {data['created_by']} tidak ditemukan sebagai pembuat"}), 404
            project.created_by = data['created_by']

        thumbnail_file = request.files.get('thumbnail')
        if thumbnail_file and getattr(thumbnail_file, 'filename', ''):
            abs_path, _url_path, fname = _save_upload('thumbnails', project.id, thumbnail_file)
            saved_files.append(abs_path)
            old_abs = resolve_thumbnail_abs(getattr(project, 'thumbnail', None))
            if old_abs:
                old_files_to_delete.append(old_abs)
            project.thumbnail = fname

        if 'contributors' in data:
            contributors_raw = data['contributors']
            contributors = _normalize_contributors(contributors_raw)
            if contributors is None:
                return jsonify({"message": "Field 'contributors' harus berupa list atau string yang dapat diparse."}), 400
            if not contributors or len(contributors) == 0:
                return jsonify({"message": "Project harus memiliki minimal 1 kontributor"}), 400

            Contributor.query.filter_by(project_id=project.id).delete()

            for user_id in contributors:
                try:
                    uid = int(user_id)
                except Exception:
                    delete_files(saved_files)
                    db.session.rollback()
                    return jsonify({"message": f"User dengan id {user_id} tidak valid sebagai kontributor"}), 404

                contributor_user = User.query.get(uid)
                if not contributor_user:
                    delete_files(saved_files)
                    db.session.rollback()
                    return jsonify({"message": f"User dengan id {uid} tidak ditemukan sebagai kontributor"}), 404

                contributor = Contributor(project_id=project.id, user_id=uid)
                db.session.add(contributor)

        db.session.commit()
        delete_files(old_files_to_delete)
        return jsonify({"message": "Proyek berhasil diperbarui!"}), 200

    except Exception as e:
        delete_files(saved_files)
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

        files_to_delete = []

        curr_thumb = getattr(project, 'thumbnail', None)
        thumb_abs = resolve_thumbnail_abs(curr_thumb)
        if thumb_abs:
            files_to_delete.append(thumb_abs)

        previews = ProjectPreview.query.filter_by(project_id=project.id).all()
        files_to_delete.extend([
            p for p in (resolve_preview_abs(getattr(pp, 'filename', None)) for pp in previews)
            if p
        ])
        ProjectPreview.query.filter_by(project_id=project.id).delete()
        db.session.delete(project)
        db.session.commit()

        delete_files(files_to_delete)

        return jsonify({"message": "Proyek berhasil dihapus!"}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({"message": f"Terjadi kesalahan server: {str(e)}"}), 500