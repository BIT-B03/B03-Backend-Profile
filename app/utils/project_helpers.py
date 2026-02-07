from __future__ import annotations

from typing import Any, List


def get_contributor_users(project: Any, *, include_creator: bool = True) -> List[Any]:
    users: List[Any] = []
    seen_ids: set[int] = set()

    if include_creator:
        creator = getattr(project, "creator", None)
        creator_id = getattr(creator, "id", None)
        if creator is not None and creator_id is not None:
            try:
                cid = int(creator_id)
            except Exception:
                cid = None
            if cid is not None and cid not in seen_ids:
                users.append(creator)
                seen_ids.add(cid)

    contributors = getattr(project, "contributors", None) or []
    for c in contributors:
        u = getattr(c, "user", None)
        uid = getattr(u, "id", None)
        if u is None or uid is None:
            continue
        try:
            uid_i = int(uid)
        except Exception:
            continue
        if uid_i in seen_ids:
            continue
        users.append(u)
        seen_ids.add(uid_i)

    return users
