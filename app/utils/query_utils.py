from typing import Tuple

from sqlalchemy import case, func, or_

from app.models.project_model import Project
from app.models.user_model import User

MAX_LIMIT = 100


def _parse_optional_int(val, name: str) -> int | None:
    if val is None or str(val).strip() == "":
        return None
    try:
        return int(str(val).strip())
    except (TypeError, ValueError) as err:
        raise ValueError(f"Parameter '{name}' harus berupa angka.") from err


def _parse_pagination(args, *, max_limit: int = MAX_LIMIT) -> tuple[int | None, int | None, int | None]:
    limit_val = _parse_optional_int(args.get("limit"), "limit")
    page_val = _parse_optional_int(args.get("page"), "page")
    offset_val = _parse_optional_int(args.get("offset"), "offset")

    if limit_val is not None:
        if limit_val <= 0:
            raise ValueError("Parameter 'limit' harus lebih dari 0.")
        if limit_val > max_limit:
            raise ValueError(f"Parameter 'limit' tidak boleh lebih dari {max_limit}.")
    if page_val is not None and page_val <= 0:
        raise ValueError("Parameter 'page' harus lebih dari 0.")
    if offset_val is not None and offset_val < 0:
        raise ValueError("Parameter 'offset' harus >= 0.")

    return limit_val, page_val, offset_val


def _apply_pagination(query, limit_val: int | None, page_val: int | None, offset_val: int | None, *, max_limit: int = MAX_LIMIT):
    if limit_val is not None:
        if offset_val is not None:
            return query.offset(offset_val).limit(limit_val)
        if page_val is not None:
            return query.offset((page_val - 1) * limit_val).limit(limit_val)
        return query.limit(limit_val)

    if offset_val is not None:
        return query.offset(offset_val).limit(max_limit)
    return query.limit(max_limit)


def _compute_meta_limit(limit_val: int | None, total_count: int, default_limit: int, *, max_limit: int = MAX_LIMIT) -> int:
    if limit_val is not None:
        return limit_val
    return min(total_count, max_limit) if total_count > 0 else default_limit


# USER QUERY
def build_filtered_user_query(base_query, args):
    args = args or {}
    search_raw = args.get("search")
    generation_raw = args.get("generation")
    position_raw = args.get("position")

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

    generation_val = _parse_optional_int(generation_raw, "generation")
    if generation_val is not None:
        query = query.filter(User.generation == generation_val)

    if position_raw is not None and str(position_raw).strip() != "":
        query = query.filter(User.position == str(position_raw).strip())

    return query


def query_user_list(base_query, args, *, order_mode: str = "id_desc") -> Tuple[list, int]:
    args = args or {}
    query = build_filtered_user_query(base_query, args)

    mentor_first = case((User.position == "Mentor", 1), else_=0)
    if order_mode == "generation_name":
        query = query.order_by(mentor_first.desc(), User.generation, User.name)
    else:
        query = query.order_by(mentor_first.desc(), User.id.desc())

    total_count = query.count()

    limit_val, page_val, offset_val = _parse_pagination(args)
    query = _apply_pagination(query, limit_val, page_val, offset_val)

    items = query.all()
    return items, total_count


def query_user_list_with_meta(
    base_query,
    args,
    *,
    order_mode: str = "generation_name",
    default_limit: int = 12,
) -> Tuple[list, int, dict]:
    args = args or {}
    items, total_count = query_user_list(base_query, args, order_mode=order_mode)

    if hasattr(args, "to_dict"):
        args_dict = args.to_dict(flat=True)
    else:
        args_dict = dict(args)
    args_dict.pop("generation", None)
    args_dict.pop("position", None)
    args_dict.pop("search", None)

    filtered_q = build_filtered_user_query(base_query, args_dict)
    gen_counts = (
        filtered_q.with_entities(User.generation.label("value"), func.count(User.id).label("count"))
        .group_by(User.generation)
        .order_by(User.generation.desc())
        .all()
    )

    generations = [{"value": int(g.value), "count": int(g.count)} for g in gen_counts]

    limit_val, page_val, _offset_val = _parse_pagination(args)
    meta = {
        "page": page_val if page_val is not None else 1,
        "limit": _compute_meta_limit(limit_val, total_count, default_limit),
        "total": total_count,
        "generations": generations,
    }

    return items, total_count, meta


# PROJECT QUERY
def query_project_list(base_query, args, *, order_mode: str = "id_desc") -> Tuple[list, int]:
    args = args or {}
    search_raw = args.get("search")
    status_raw = args.get("status")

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
        query = query.filter(Project.status == str(status_raw).strip())

    if order_mode == "created_at_desc":
        query = query.order_by(Project.created_at.desc(), Project.id.desc())
    else:
        query = query.order_by(Project.id.desc())

    total_count = query.count()

    limit_val, page_val, offset_val = _parse_pagination(args)
    query = _apply_pagination(query, limit_val, page_val, offset_val)

    items = query.all()
    return items, total_count


def query_project_list_with_meta(
    base_query,
    args,
    *,
    order_mode: str = "created_at_desc",
    default_limit: int = 12,
) -> Tuple[list, int, dict]:
    args = args or {}
    items, total_count = query_project_list(base_query, args, order_mode=order_mode)

    limit_val, page_val, _offset_val = _parse_pagination(args)
    meta = {
        "page": page_val if page_val is not None else 1,
        "limit": _compute_meta_limit(limit_val, total_count, default_limit),
        "total": total_count,
    }

    return items, total_count, meta
