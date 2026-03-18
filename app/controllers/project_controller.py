from flask import current_app, jsonify, request
import os
from app.models.project_model import Project
from app.models.user_model import User
from app.models.contributors_model import Contributor
from app.extensions import db
from sqlalchemy.orm import joinedload
from app.schemas.project_schema import ProjectListSchema, ProjectDetailSchema, ProjectCreateSchema, ProjectEditSchema
from marshmallow import ValidationError
from flask_jwt_extended import get_jwt, get_jwt_identity
from app.models.project_preview_model import ProjectPreview
from app.utils.id_hash import encode_id, decode_id
from app.utils.file_ops import _normalize_contributors, _save_upload, delete_files, save_preview_files, resolve_thumbnail_abs, resolve_preview_abs, parse_request_data
from app.utils.query_utils import query_project_list_with_meta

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

        creator_id = decode_id(data['created_by'])
        user = User.query.get(creator_id)
        if not user:
            return jsonify({"message": f"User dengan id {creator_id} tidak ditemukan"}), 404

        contributors_raw = data.get('contributors')
        contributors_norm = _normalize_contributors(contributors_raw)
        if contributors_norm is None:
            return jsonify({"message": "Field 'contributors' harus berupa list atau string yang dapat diparse."}), 400

        contributors_decoded = []
        for h in contributors_norm:
            try:
                contributors_decoded.append(decode_id(h))
            except Exception:
                return jsonify({"message": f"User dengan id {h} tidak valid sebagai kontributor (invalid hashed_id)."}), 400

        if not contributors_decoded:
            return jsonify({"message": "Project harus memiliki minimal 1 kontributor."}), 400

        payload = {
            'title': data.get('title'),
            'description': data.get('description'),
            'short_description': data.get('short_description'),
            'thumbnail': data.get('thumbnail'),
            'status': data.get('status'),
            'created_by': creator_id,
            'contributors': contributors_decoded,
        }

        schema = ProjectCreateSchema()
        try:
            loaded = schema.load(payload)
        except ValidationError as err:
            return jsonify({"message": err.messages}), 400

        new_project = Project(
            title=loaded['title'],
            description=loaded.get('description', ''),
            short_description=loaded.get('short_description'),
            thumbnail=(os.path.basename(loaded.get('thumbnail')) if loaded.get('thumbnail') else None),
            status=loaded.get('status', 'on_progress'),
            created_by=creator_id
        )
        db.session.add(new_project)
        db.session.flush()

        thumbnail_file = request.files.get('thumbnail')
        if thumbnail_file and getattr(thumbnail_file, 'filename', ''):
            thumb_path, _thumb_url, thumb_filename = _save_upload('thumbnails', new_project.id, thumbnail_file)
            saved_files.append(thumb_path)
            new_project.thumbnail = thumb_filename

        for uid in loaded.get('contributors', []):
            try:
                check_uid = int(uid)
            except Exception:
                delete_files(saved_files)
                db.session.rollback()
                return jsonify({"message": f"User dengan id {uid} tidak valid sebagai kontributor"}), 404
            contributor_user = User.query.get(check_uid)
            if not contributor_user:
                delete_files(saved_files)
                db.session.rollback()
                return jsonify({"message": f"User dengan id {uid} tidak ditemukan sebagai kontributor"}), 404
            contributor = Contributor(project_id=new_project.id, user_id=check_uid)
            db.session.add(contributor)

        if 'previews' in data:
            return jsonify({"message": "Field 'previews' is not accepted. Use 'preview' instead."}), 400

        preview_files = request.files.getlist('preview')
        existing_previews_raw = data.get('existing_previews')  # JSON string dari frontend
        has_preview_change = existing_previews_raw is not None or bool(preview_files)

        if has_preview_change:
            # Parse JSON array filename yang ingin dipertahankan
            kept_filenames = set()
            if existing_previews_raw is not None:
                try:
                    import json
                    parsed = json.loads(existing_previews_raw) if isinstance(existing_previews_raw, str) else existing_previews_raw
                    if isinstance(parsed, list):
                        kept_filenames = set(f for f in parsed if f)
                except (ValueError, TypeError):
                    return jsonify({"message": "Field 'existing_previews' harus berupa JSON array string."}), 400

            # Hapus dari DB + disk yang TIDAK ada di kept_filenames
            existing_db = ProjectPreview.query.filter_by(project_id=new_project.id).all()
            for pp in existing_db:
                fname = getattr(pp, 'filename', None)
                if not fname:
                    continue
                if fname not in kept_filenames:
                    abs_path = resolve_preview_abs(fname)
                    if abs_path:
                        saved_files.append(abs_path)
                    db.session.delete(pp)

            # Simpan file upload baru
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

        created_by_hash = request.args.get('created_by')
        mine_flag = request.args.get('mine')

        q = Project.query.options(
            joinedload(Project.contributors).joinedload(Contributor.user),
            joinedload(Project.creator)
        )

        if created_by_hash:
            try:
                cb_id = decode_id(created_by_hash)
            except Exception:
                return jsonify({"message": "Invalid created_by hashed_id"}), 400
            q = q.filter(Project.created_by == cb_id)
        elif mine_flag:
            try:
                requester_id = int(get_jwt_identity())
            except Exception:
                return jsonify({"message": "Endpoint ini hanya untuk user terdaftar."}), 403
            q = q.filter(Project.created_by == requester_id)

        try:
            projects, total_count, meta = query_project_list_with_meta(
                q, request.args, order_mode='created_at_desc'
            )
        except ValueError as err:
            return jsonify({"message": str(err)}), 400

        if total_count == 0:
            return jsonify({"message": "Tidak ada data proyek yang ditemukan"}), 404

        schema = ProjectListSchema(many=True)
        data = schema.dump(projects)

        return jsonify({
            "message": "Data proyek berhasil diambil",
            "count": total_count,
            "data": data,
            "meta": meta,
        }), 200

    except Exception as e:
        return jsonify({"message": f"Terjadi kesalahan server: {str(e)}"}), 500


# [READ] Project stats (public)
def get_project_stats_controller():
    try:
        if request.method != 'GET':
            return jsonify({"message": "Method Not Allowed"}), 405

        total = Project.query.count()
        progress = Project.query.filter(Project.status == 'on_progress').count()
        complete = Project.query.filter(Project.status == 'completed').count()

        return jsonify({
            "total": total,
            "progress": progress,
            "complete": complete
        }), 200

    except Exception as e:
        return jsonify({"message": f"Terjadi kesalahan server: {str(e)}"}), 500


# [READ] Project by ID
def get_project_by_id_controller(project_id):
    try:
        if request.method != 'GET':
            return jsonify({"message": "Method Not Allowed"}), 405

        project = Project.query.options(
            joinedload(Project.contributors).joinedload(Contributor.user),
            joinedload(Project.creator)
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

        processed = {}
        if 'title' in data:
            processed['title'] = data.get('title')
        if 'description' in data:
            processed['description'] = data.get('description')
        if 'short_description' in data:
            processed['short_description'] = data.get('short_description')
        if 'thumbnail' in data:
            processed['thumbnail'] = data.get('thumbnail')
        if 'status' in data:
            processed['status'] = data.get('status')

        if 'created_by' in data and data.get('created_by'):
            try:
                processed['created_by'] = decode_id(data.get('created_by'))
            except Exception:
                return jsonify({"message": "Field 'created_by' harus berupa hashed_id yang valid."}), 400

        if 'contributors' in data:
            norm = _normalize_contributors(data.get('contributors'))
            if norm is None:
                return jsonify({"message": "Field 'contributors' harus berupa list atau string yang dapat diparse."}), 400
            decoded = []
            for h in norm:
                try:
                    decoded.append(decode_id(h))
                except Exception:
                    return jsonify({"message": f"User dengan id {h} tidak valid sebagai kontributor (invalid hashed_id)."}), 400
            processed['contributors'] = decoded

        schema = ProjectEditSchema()
        try:
            loaded = schema.load(processed or {})
        except ValidationError as err:
            return jsonify({"message": err.messages}), 400

        claims = get_jwt()
        requester_role = claims.get('role')
        requester_identity = get_jwt_identity()

        if requester_role not in ('admin', 'superuser'):
            try:
                requester_id = int(requester_identity)
            except Exception:
                return jsonify({"message": "Akses ditolak. Identitas peminta tidak valid."}), 403
            if requester_id != project.created_by:
                return jsonify({"message": "Akses ditolak. Hanya pembuat proyek & admin yang dapat mengedit."}), 403

        if 'title' in loaded:
            project.title = loaded['title']
        if 'description' in loaded:
            project.description = loaded['description']
        if 'short_description' in loaded:
            project.short_description = loaded['short_description']
        if 'thumbnail' in loaded:
            incoming_thumb = loaded['thumbnail']
            if incoming_thumb:
                project.thumbnail = os.path.basename(incoming_thumb)
        
        if 'previews' in data:
            return jsonify({"message": "Field 'previews' is not accepted. Use 'preview' instead."}), 400

        preview_files = request.files.getlist('preview')
        existing_previews_raw = data.get('existing_previews')  # JSON string dari frontend
        has_preview_change = existing_previews_raw is not None or bool(preview_files)

        if has_preview_change:
            # Parse JSON array filename yang ingin dipertahankan
            kept_filenames = set()
            if existing_previews_raw is not None:
                try:
                    import json
                    parsed = json.loads(existing_previews_raw) if isinstance(existing_previews_raw, str) else existing_previews_raw
                    if isinstance(parsed, list):
                        kept_filenames = set(f for f in parsed if f)
                except (ValueError, TypeError):
                    return jsonify({"message": "Field 'existing_previews' harus berupa JSON array string."}), 400

            # Hapus dari DB + disk yang TIDAK ada di kept_filenames
            existing_db = ProjectPreview.query.filter_by(project_id=project.id).all()
            for pp in existing_db:
                fname = getattr(pp, 'filename', None)
                if not fname:
                    continue
                if fname not in kept_filenames:
                    abs_path = resolve_preview_abs(fname)
                    if abs_path:
                        old_files_to_delete.append(abs_path)
                    db.session.delete(pp)

            # Simpan file upload baru
            if preview_files:
                saved_paths, filenames = save_preview_files(project.id, preview_files)
                saved_files.extend(saved_paths)
                for filename in filenames:
                    db.session.add(ProjectPreview(project_id=project.id, filename=filename))

        if 'status' in loaded:
            project.status = loaded['status']

        if 'created_by' in loaded:
            creator_id = loaded.get('created_by')
            if creator_id is None:
                return jsonify({"message": "Field 'created_by' harus berupa hashed_id yang valid."}), 400
            creator = User.query.get(creator_id)
            if not creator:
                return jsonify({"message": f"User dengan id {creator_id} tidak ditemukan sebagai pembuat"}), 404
            project.created_by = creator_id

        thumbnail_file = request.files.get('thumbnail')
        if thumbnail_file and getattr(thumbnail_file, 'filename', ''):
            abs_path, _url_path, fname = _save_upload('thumbnails', project.id, thumbnail_file)
            saved_files.append(abs_path)
            old_abs = resolve_thumbnail_abs(getattr(project, 'thumbnail', None))
            if old_abs:
                old_files_to_delete.append(old_abs)
            project.thumbnail = fname

        if 'contributors' in loaded:
            contributors = loaded['contributors']
            if not contributors or len(contributors) == 0:
                return jsonify({"message": "Project harus memiliki minimal 1 kontributor"}), 400

            Contributor.query.filter_by(project_id=project.id).delete()

            for uid in contributors:
                try:
                    check_uid = int(uid)
                except Exception:
                    delete_files(saved_files)
                    db.session.rollback()
                    return jsonify({"message": f"User dengan id {uid} tidak valid sebagai kontributor"}), 404

                contributor_user = User.query.get(check_uid)
                if not contributor_user:
                    delete_files(saved_files)
                    db.session.rollback()
                    return jsonify({"message": f"User dengan id {uid} tidak ditemukan sebagai kontributor"}), 404

                contributor = Contributor(project_id=project.id, user_id=check_uid)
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

        claims = get_jwt()
        requester_role = claims.get('role')
        requester_identity = get_jwt_identity()

        if requester_role not in ('admin', 'superuser'):
            try:
                requester_id = int(requester_identity)
            except Exception:
                return jsonify({"message": "Akses ditolak. Identitas peminta tidak valid."}), 403
            if requester_id != project.created_by:
                return jsonify({"message": "Akses ditolak. Hanya pembuat proyek & admin yang dapat menghapus."}), 403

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

def get_invited_projects_controller():
    try:
        if request.method != 'GET':
            return jsonify({"message": "Method Not Allowed"}), 405

        identity = get_jwt_identity()
        try:
            user_id = int(identity)
        except Exception:
            return jsonify({"message": "Endpoint ini hanya untuk user terdaftar."}), 403

        projects = Project.query.options(
            joinedload(Project.contributors).joinedload(Contributor.user),
            joinedload(Project.creator)
        ).filter(
            Project.contributors.any(Contributor.user_id == user_id),
            Project.created_by != user_id
        ).order_by(Project.created_at.desc()).all()

        if not projects:
            return jsonify({"message": "Tidak ada proyek undangan yang ditemukan."}), 404

        schema = ProjectListSchema(many=True)
        data = schema.dump(projects)
        return jsonify({
            "message": "Daftar proyek tempat Anda diundang sebagai kontributor",
            "count": len(data),
            "data": data
        }), 200
    except Exception as e:
        return jsonify({"message": f"Terjadi kesalahan server: {str(e)}"}), 500