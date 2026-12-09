import uuid

from faker import Faker
from werkzeug.security import generate_password_hash

from app.models.pelamar_model import Pelamar
from app.models.sosmed_model import Sosmed
from app.models.user_model import User


def create_user(
    db_session,
    *,
    name: str | None = None,
    username: str | None = None,
    password: str = "ValidPass123!",
    generation: int = 2024,
    bio: str | None = None,
    deskripsi: str | None = None,
    email: str | None = None,
    role: str = "user",
    position: str = "Members",
    avatar_url: str | None = None,
    display_url: str | None = None,
) -> User:
    """Create a User entity in local scope without assertions or permanent commits."""
    fake = Faker()
    suffix = uuid.uuid4().hex[:8]
    user = User(
        name=name or fake.name(),
        username=username or f"user_{suffix}",
        password=generate_password_hash(password),
        generation=generation,
        bio=bio if bio is not None else fake.sentence(),
        deskripsi=deskripsi,
        email=email or f"user_{suffix}@example.test",
        role=role,
        position=position,
        avatar_url=avatar_url,
        display_url=display_url,
    )
    db_session.add(user)
    db_session.flush()
    return user


def create_sosmed(
    db_session,
    user: User,
    *,
    github: str | None = None,
    linkedin: str | None = None,
    instagram: str | None = None,
    facebook: str | None = None,
    youtube: str | None = None,
) -> Sosmed:
    """Create a Sosmed record attached to an existing parent User."""
    sosmed = Sosmed(
        user_id=user.id,
        github=github or f"https://github.com/{user.username}",
        linkedin=linkedin,
        instagram=instagram,
        facebook=facebook,
        youtube=youtube,
    )
    db_session.add(sosmed)
    db_session.flush()
    return sosmed


def create_pelamar(
    db_session,
    *,
    name: str | None = None,
    username: str | None = None,
    password: str = "ApplicantPass123!",
    generation: str = "2024",
    bio: str | None = None,
    email: str | None = None,
    cv_file: str | None = None,
    status: str = "pending",
    created_at=None,
) -> Pelamar:
    """Create a Pelamar entity in local scope without assertions or permanent commits."""
    fake = Faker()
    suffix = uuid.uuid4().hex[:8]
    uname = username or f"applicant_{suffix}"
    pelamar = Pelamar(
        name=name or fake.name(),
        username=uname,
        password=generate_password_hash(password),
        generation=str(generation),
        bio=bio if bio is not None else fake.sentence(),
        email=email or f"{uname}@example.test",
        cv_file=cv_file or f"{uname}_cv.pdf",
        status=status,
    )
    if created_at is not None:
        pelamar.created_at = created_at
    db_session.add(pelamar)
    db_session.flush()
    return pelamar
