import pytest
from flask_jwt_extended import create_access_token
from sqlalchemy import event

from app import create_app
from app.extensions import db as _db


def _configure_sqlite_savepoint_hooks(engine):
    """Configure pysqlite so SQLAlchemy 2.0 nested SAVEPOINTs work reliably."""
    if engine.dialect.name != "sqlite":
        return

    @event.listens_for(engine, "connect")
    def _do_connect(dbapi_connection, connection_record):
        dbapi_connection.isolation_level = None
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    @event.listens_for(engine, "begin")
    def _do_begin(conn):
        conn.exec_driver_sql("BEGIN")


@pytest.fixture(scope="session")
def app():
    """Session-scoped Flask application configured with TestingConfig."""
    application = create_app(config_object="config.TestingConfig")

    with application.app_context():
        import app.models  # noqa: F401 - ensure all models are registered before create_all

        _configure_sqlite_savepoint_hooks(_db.engine)
        _db.create_all()

    yield application

    with application.app_context():
        _db.session.remove()
        _db.drop_all()
        _db.engine.dispose()


@pytest.fixture(scope="function")
def client(app):
    """Flask test client for black-box HTTP endpoint testing."""
    return app.test_client()


@pytest.fixture(scope="function")
def make_auth_headers(app):
    """Build Authorization Bearer headers for any seeded User without calling /login."""

    def _make(user=None, *, identity=None, role="user", position="Members"):
        if user is not None:
            uid = str(user.id)
            claims = {"role": user.role, "position": user.position}
        else:
            uid = str(identity)
            claims = {"role": role, "position": position}

        with app.app_context():
            token = create_access_token(identity=uid, additional_claims=claims)
        return {"Authorization": f"Bearer {token}"}

    return _make


@pytest.fixture(scope="function")
def superuser_headers(app):
    """Build Authorization Bearer headers for the built-in Superuser identity."""
    with app.app_context():
        token = create_access_token(
            identity="Superuser",
            additional_claims={"role": "superuser"},
        )
    return {"Authorization": f"Bearer {token}"}
