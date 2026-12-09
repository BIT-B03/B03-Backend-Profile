import pytest
from flask_sqlalchemy.session import Session as FlaskSASession

from app.extensions import db as _db


@pytest.fixture(scope="function")
def db_session(app, monkeypatch):
    """Isolate every test inside an outer transaction + SQLAlchemy 2.0 savepoint."""
    original_get_bind = FlaskSASession.get_bind

    def _get_bind_preferring_session_bind(self, mapper=None, clause=None, bind=None, **kwargs):
        if bind is None and self.bind is not None:
            return self.bind
        return original_get_bind(self, mapper=mapper, clause=clause, bind=bind, **kwargs)

    monkeypatch.setattr(FlaskSASession, "get_bind", _get_bind_preferring_session_bind)

    with app.app_context():
        connection = _db.engine.connect()
        transaction = connection.begin()

        _db.session.remove()
        _db.session.configure(
            bind=connection,
            join_transaction_mode="create_savepoint",
        )

        try:
            yield _db.session
        finally:
            _db.session.remove()
            _db.session.configure(bind=None)
            if transaction.is_active:
                transaction.rollback()
            connection.close()
