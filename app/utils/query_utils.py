from typing import Tuple
from sqlalchemy import or_, case, func
from app.models.user_model import User
from app.models.project_model import Project

# USER QUERY
def build_filtered_user_query(base_query, args):
    search_raw = args.get('search')
    generation_raw = args.get('generation')
    position_raw = args.get('position')

    query = base_query

    if search_raw is not None and str(search_raw).strip() != "":
        search_val = str(search_raw).strip()
        like_term = f"%{search_val}%"
        query = query.filter(
            or_(
                User.name.ilike(like_term),
                User.username.ilike(like_term),
                User.email.ilike(like_term),
            )
        )

    if generation_raw is not None and str(generation_raw).strip() != "":
        try:
            generation_val = int(generation_raw)
        except Exception:
            raise ValueError("Parameter 'generation' harus berupa angka.")
        query = query.filter(User.generation == generation_val)

    if position_raw is not None and str(position_raw).strip() != "":
        query = query.filter(User.position == position_raw)

    return query


def query_user_list(base_query, args, *, order_mode: str = 'id_desc') -> Tuple[list, int]:
    query = build_filtered_user_query(base_query, args)

    mentor_first = case((User.position == 'Mentor', 1), else_=0)
    if order_mode == 'generation_name':
        query = query.order_by(mentor_first.desc(), User.generation, User.name)
    else:
        query = query.order_by(mentor_first.desc(), User.id.desc())

    # total count after filters
    total_count = query.count()

    # Pagination parsing
    def _parse_int(val, name):
        if val is None or str(val).strip() == "":
            return None
        try:
            return int(val)
        except Exception:
            raise ValueError(f"Parameter '{name}' harus berupa angka.")

    limit_raw = args.get('limit')
    page_raw = args.get('page')
    offset_raw = args.get('offset')

    limit_val = _parse_int(limit_raw, 'limit')
    page_val = _parse_int(page_raw, 'page')
    offset_val = _parse_int(offset_raw, 'offset')

    if limit_val is not None and limit_val <= 0:
        raise ValueError("Parameter 'limit' harus lebih dari 0.")
    if page_val is not None and page_val <= 0:
        raise ValueError("Parameter 'page' harus lebih dari 0.")
    if offset_val is not None and offset_val < 0:
        raise ValueError("Parameter 'offset' harus >= 0.")

    if limit_val is not None:
        if offset_val is not None:
            query = query.offset(offset_val).limit(limit_val)
        elif page_val is not None:
            query = query.offset((page_val - 1) * limit_val).limit(limit_val)
        else:
            query = query.limit(limit_val)
    elif offset_val is not None:
        query = query.offset(offset_val)

    items = query.all()
    return items, total_count

def query_user_list_with_meta(base_query, args, *, order_mode: str = 'generation_name', default_limit: int = 12) -> Tuple[list, int, dict]:
    items, total_count = query_user_list(base_query, args, order_mode=order_mode)

    if hasattr(args, 'to_dict'):
        args_dict = args.to_dict(flat=True)
    else:
        args_dict = dict(args or {})
    args_dict.pop('generation', None)
    args_dict.pop('position', None)
    args_dict.pop('search', None)

    filtered_q = build_filtered_user_query(base_query, args_dict)
    gen_counts = (
        filtered_q.with_entities(User.generation.label('value'), func.count(User.id).label('count'))
        .group_by(User.generation)
        .order_by(User.generation.desc())
        .all()
    )

    generations = [{"value": int(g.value), "count": int(g.count)} for g in gen_counts]

    def _parse_int(val, default):
        try:
            return int(val)
        except Exception:
            return default

    limit_val = _parse_int(args_dict.get('limit') or args.get('limit'), default_limit)
    page_val = _parse_int(args_dict.get('page') or args.get('page'), 1)

    meta = {
        'page': page_val,
        'limit': limit_val,
        'total': total_count,
        'generations': generations,
    }

    return items, total_count, meta

# PROJECT QUERY
def query_project_list(base_query, args, *, order_mode: str = 'id_desc') -> Tuple[list, int]:
    search_raw = args.get('search')
    status_raw = args.get('status')

    query = base_query

    if search_raw is not None and str(search_raw).strip() != "":
        search_val = str(search_raw).strip()
        like_term = f"%{search_val}%"
        query = query.filter(
            or_(
                Project.title.ilike(like_term),
                Project.description.ilike(like_term),
                Project.short_description.ilike(like_term),
            )
        )

    if status_raw is not None and str(status_raw).strip() != "":
        query = query.filter(Project.status == status_raw)

    # Ordering
    if order_mode == 'created_at_desc':
        query = query.order_by(Project.created_at.desc(), Project.id.desc())
    else:
        query = query.order_by(Project.id.desc())

    # total count after filters
    total_count = query.count()

    # Pagination parsing
    def _parse_int(val, name):
        if val is None or str(val).strip() == "":
            return None
        try:
            return int(val)
        except Exception:
            raise ValueError(f"Parameter '{name}' harus berupa angka.")

    limit_raw = args.get('limit')
    page_raw = args.get('page')
    offset_raw = args.get('offset')

    limit_val = _parse_int(limit_raw, 'limit')
    page_val = _parse_int(page_raw, 'page')
    offset_val = _parse_int(offset_raw, 'offset')

    if limit_val is not None and limit_val <= 0:
        raise ValueError("Parameter 'limit' harus lebih dari 0.")
    if page_val is not None and page_val <= 0:
        raise ValueError("Parameter 'page' harus lebih dari 0.")
    if offset_val is not None and offset_val < 0:
        raise ValueError("Parameter 'offset' harus >= 0.")

    if limit_val is not None:
        if offset_val is not None:
            query = query.offset(offset_val).limit(limit_val)
        elif page_val is not None:
            query = query.offset((page_val - 1) * limit_val).limit(limit_val)
        else:
            query = query.limit(limit_val)
    elif offset_val is not None:
        query = query.offset(offset_val)

    items = query.all()
    return items, total_count


def query_project_list_with_meta(base_query, args, *, order_mode: str = 'created_at_desc', default_limit: int = 12) -> Tuple[list, int, dict]:
    items, total_count = query_project_list(base_query, args, order_mode=order_mode)

    if hasattr(args, 'to_dict'):
        args_dict = args.to_dict(flat=True)
    else:
        args_dict = dict(args or {})

    def _parse_int(val, default):
        try:
            return int(val)
        except Exception:
            return default

    limit_val = _parse_int(args_dict.get('limit') or args.get('limit'), default_limit)
    page_val = _parse_int(args_dict.get('page') or args.get('page'), 1)

    meta = {
        'page': page_val,
        'limit': limit_val,
        'total': total_count,
    }

    return items, total_count, meta
