from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from firebase_admin import auth as firebase_auth
import pytest
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker

from app.core import auth as auth_module
from app.core import firebase_admin as firebase_admin_module
from app.database.session import Base, get_db
from app.api.routes import auth_router
from app.database import session as database_session


@pytest.fixture()
def db_session(tmp_path: Path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'firebase-auth.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    test_session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    session = test_session()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def _settings(path: str = "", *, check_revoked: bool = False):
    return SimpleNamespace(
        firebase_project_id="circuitproof",
        firebase_service_account_path=path,
        firebase_check_revoked_tokens=check_revoked,
        app_env="test",
    )


def test_missing_service_account_path_fails_with_configuration_error(monkeypatch):
    monkeypatch.setattr(firebase_admin_module, "get_settings", lambda: _settings())

    with pytest.raises(firebase_admin_module.FirebaseAdminConfigurationError, match="FIREBASE_SERVICE_ACCOUNT_PATH"):
        firebase_admin_module.get_firebase_app()


def test_init_db_adds_legacy_password_columns_without_losing_users(monkeypatch, tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'legacy-users.db'}")
    with engine.begin() as connection:
        connection.exec_driver_sql(
            """
            CREATE TABLE users (
                id VARCHAR(36) PRIMARY KEY NOT NULL,
                firebase_uid VARCHAR(128),
                email VARCHAR(255) NOT NULL UNIQUE,
                full_name VARCHAR(255) NOT NULL,
                role VARCHAR(64) NOT NULL DEFAULT 'engineer',
                phone VARCHAR(32),
                google_subject VARCHAR(255),
                auth_provider VARCHAR(32) NOT NULL DEFAULT 'password',
                avatar_url VARCHAR(512),
                is_active BOOLEAN NOT NULL DEFAULT 1,
                created_at DATETIME NOT NULL,
                last_login_at DATETIME
            )
            """
        )
        connection.exec_driver_sql(
            "INSERT INTO users (id, email, full_name, created_at) "
            "VALUES ('existing-user', 'existing@example.com', 'Existing User', CURRENT_TIMESTAMP)"
        )
    monkeypatch.setattr(database_session, "engine", engine)

    try:
        database_session.init_db()
        columns = {column["name"] for column in inspect(engine).get_columns("users")}
        with engine.connect() as connection:
            preserved_user = connection.exec_driver_sql(
                "SELECT id, email FROM users WHERE id = 'existing-user'"
            ).one()
        assert {"password_salt", "password_hash"}.issubset(columns)
        assert preserved_user == ("existing-user", "existing@example.com")
    finally:
        engine.dispose()


def test_relative_or_missing_credential_path_is_rejected(monkeypatch, tmp_path):
    relative_settings = _settings("credentials/circuitproof-firebase.json")
    monkeypatch.setattr(firebase_admin_module, "get_settings", lambda: relative_settings)
    with pytest.raises(firebase_admin_module.FirebaseAdminConfigurationError, match="absolute"):
        firebase_admin_module.get_firebase_app()

    missing_path = tmp_path / "missing.json"
    monkeypatch.setattr(
        firebase_admin_module,
        "get_settings",
        lambda: _settings(str(missing_path)),
    )
    with pytest.raises(firebase_admin_module.FirebaseAdminConfigurationError, match="not found"):
        firebase_admin_module.get_firebase_app()


def test_service_account_project_mismatch_is_rejected(monkeypatch, tmp_path):
    credential_file = tmp_path / "credentials.json"
    credential_file.touch()
    monkeypatch.setattr(firebase_admin_module, "get_settings", lambda: _settings(str(credential_file)))
    monkeypatch.setattr(firebase_admin_module.firebase_admin, "get_app", lambda: _raise_no_app())
    monkeypatch.setattr(
        firebase_admin_module.credentials,
        "Certificate",
        lambda _path: SimpleNamespace(project_id="another-project"),
    )

    with pytest.raises(firebase_admin_module.FirebaseAdminConfigurationError, match="different project"):
        firebase_admin_module.get_firebase_app()


def test_invalid_service_account_credentials_fail_gracefully(monkeypatch, tmp_path, caplog):
    credential_file = tmp_path / "credentials.json"
    credential_file.touch()
    monkeypatch.setattr(firebase_admin_module, "get_settings", lambda: _settings(str(credential_file)))
    monkeypatch.setattr(firebase_admin_module.firebase_admin, "get_app", _raise_no_app)

    def reject_certificate(_path):
        raise ValueError('{"private_key":"must-not-be-logged"}')

    monkeypatch.setattr(
        firebase_admin_module.credentials,
        "Certificate",
        reject_certificate,
    )
    with caplog.at_level("WARNING"):
        with pytest.raises(
            firebase_admin_module.FirebaseAdminConfigurationError,
            match="could not load",
        ):
            firebase_admin_module.get_firebase_app()
    assert "must-not-be-logged" not in caplog.text


def test_invalid_token_diagnostic_does_not_log_the_token(monkeypatch, caplog):
    token = "eyJheader.payload.signature"
    monkeypatch.setattr(auth_module, "get_settings", lambda: _settings())
    monkeypatch.setattr(auth_module, "get_firebase_app", lambda: object())

    def reject_token(id_token, **_kwargs):
        raise firebase_auth.InvalidIdTokenError(f"Rejected {id_token}")

    monkeypatch.setattr(auth_module.firebase_auth, "verify_id_token", reject_token)
    with caplog.at_level("WARNING"):
        with pytest.raises(HTTPException):
            auth_module.verify_firebase_id_token(token)
    assert token not in caplog.text


def test_firebase_admin_initializes_once(monkeypatch, tmp_path):
    credential_file = tmp_path / "credentials.json"
    credential_file.touch()
    app = SimpleNamespace(project_id="circuitproof")
    state: dict[str, object | None] = {"app": None}
    calls = []

    def get_app():
        if state["app"] is None:
            raise ValueError("not initialized")
        return state["app"]

    def initialize_app(credential, options):
        calls.append((credential, options))
        state["app"] = app
        return app

    monkeypatch.setattr(firebase_admin_module, "get_settings", lambda: _settings(str(credential_file)))
    monkeypatch.setattr(firebase_admin_module.firebase_admin, "get_app", get_app)
    monkeypatch.setattr(firebase_admin_module.firebase_admin, "initialize_app", initialize_app)
    monkeypatch.setattr(
        firebase_admin_module.credentials,
        "Certificate",
        lambda _path: SimpleNamespace(project_id="circuitproof"),
    )

    assert firebase_admin_module.get_firebase_app() is app
    assert firebase_admin_module.get_firebase_app() is app
    assert len(calls) == 1
    assert calls[0][1] == {"projectId": "circuitproof"}


def test_invalid_id_token_is_rejected_and_project_app_is_passed(monkeypatch):
    settings = _settings(check_revoked=True)
    app = SimpleNamespace(project_id="circuitproof")
    verification_calls = []

    def verify(token, **kwargs):
        verification_calls.append((token, kwargs))
        if token == "valid-token":
            return {"uid": "valid-uid"}
        return _raise_invalid_token()

    monkeypatch.setattr(auth_module, "get_settings", lambda: settings)
    monkeypatch.setattr(auth_module, "get_firebase_app", lambda: app)
    monkeypatch.setattr(auth_module.firebase_auth, "verify_id_token", verify)
    assert auth_module.verify_firebase_id_token("valid-token") == {"uid": "valid-uid"}
    with pytest.raises(HTTPException) as error:
        auth_module.verify_firebase_id_token("invalid-token")
    assert error.value.status_code == 401
    assert verification_calls[0][1] == {"app": app, "check_revoked": True}


@pytest.mark.parametrize(
    ("exception_type", "status_code", "message"),
    [
        (firebase_auth.InvalidIdTokenError, 401, "Firebase ID token is invalid."),
        (firebase_auth.ExpiredIdTokenError, 401, "Firebase ID token has expired."),
        (firebase_auth.RevokedIdTokenError, 401, "Firebase ID token has been revoked."),
        (firebase_auth.CertificateFetchError, 503, "Firebase token verification is temporarily unavailable."),
    ],
)
def test_firebase_verification_errors_are_classified(
    monkeypatch, exception_type, status_code, message
):
    monkeypatch.setattr(auth_module, "get_settings", lambda: _settings())
    monkeypatch.setattr(auth_module, "get_firebase_app", lambda: object())

    def fail_verification(*_args, **_kwargs):
        raise _firebase_error(exception_type)

    monkeypatch.setattr(auth_module.firebase_auth, "verify_id_token", fail_verification)
    with pytest.raises(HTTPException) as error:
        auth_module.verify_firebase_id_token("test-token")
    assert error.value.status_code == status_code
    assert error.value.detail == message


def test_missing_admin_configuration_returns_service_unavailable(monkeypatch):
    monkeypatch.setattr(auth_module, "get_settings", lambda: _settings())
    monkeypatch.setattr(
        auth_module,
        "get_firebase_app",
        lambda: _raise_missing_configuration(),
    )

    with pytest.raises(HTTPException) as error:
        auth_module.verify_firebase_id_token("test-token")
    assert error.value.status_code == 503
    assert "FIREBASE_SERVICE_ACCOUNT_PATH" in error.value.detail


def test_user_profile_is_created_then_updated_idempotently(db_session, monkeypatch):
    monkeypatch.setattr(
        auth_module,
        "verify_firebase_id_token",
        lambda _token: {
            "uid": "firebase-user-1",
            "email": "engineer@example.com",
            "email_verified": True,
            "name": "First Name",
            "firebase": {"sign_in_provider": "google.com"},
        },
    )

    created = auth_module.current_user("Bearer verified-token", db_session)
    created_id = created.id
    assert created.firebase_uid == "firebase-user-1"
    assert created.email == "engineer@example.com"
    assert created.full_name == "First Name"

    monkeypatch.setattr(
        auth_module,
        "verify_firebase_id_token",
        lambda _token: {
            "uid": "firebase-user-1",
            "email": "engineer@example.com",
            "email_verified": True,
            "name": "Updated Name",
            "firebase": {"sign_in_provider": "google.com"},
        },
    )
    returned = auth_module.current_user("Bearer refreshed-token", db_session)
    assert returned.id == created_id
    assert returned.full_name == "Updated Name"
    assert db_session.query(auth_module.User).count() == 1


def test_unverified_email_does_not_link_another_account(db_session, monkeypatch):
    from app.models.db_models import User

    existing = User(
        firebase_uid="original-firebase-uid",
        email="claimed@example.com",
        full_name="Original Account",
    )
    db_session.add(existing)
    db_session.commit()
    monkeypatch.setattr(
        auth_module,
        "verify_firebase_id_token",
        lambda _token: {
            "uid": "different-firebase-uid",
            "email": "claimed@example.com",
            "email_verified": False,
        },
    )

    auth_module.current_user("Bearer verified-token", db_session)
    separate_user = db_session.query(User).filter(
        User.firebase_uid == "different-firebase-uid"
    ).one()
    assert separate_user.email == "different-firebase-uid@firebase.circuitproof.local"
    assert db_session.query(User).count() == 2


def test_session_route_requires_bearer_and_syncs_profile(db_session, monkeypatch):
    app = FastAPI()
    app.include_router(auth_router)

    def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db

    def verify_session_token(token):
        if token == "firebase-id-token":
            return {
                "uid": "session-firebase-uid",
                "email": "session@example.com",
                "email_verified": True,
                "name": "Session Engineer",
            }
        raise HTTPException(status_code=401, detail="Firebase ID token is invalid.")

    monkeypatch.setattr(auth_module, "verify_firebase_id_token", verify_session_token)

    with TestClient(app) as client:
        missing = client.post("/api/auth/session")
        assert missing.status_code == 401
        success = client.post(
            "/api/auth/session",
            headers={"Authorization": "Bearer firebase-id-token"},
        )
        assert success.status_code == 200
        assert success.json()["user"]["firebase_uid"] == "session-firebase-uid"
        invalid = client.post(
            "/api/auth/session",
            headers={"Authorization": "Bearer invalid-token"},
        )
        assert invalid.status_code == 401


def _raise_no_app():
    raise ValueError("no default app")


def _raise_invalid_token():
    raise firebase_auth.InvalidIdTokenError("invalid test token")


def _raise_missing_configuration():
    raise firebase_admin_module.FirebaseAdminConfigurationError(
        "FIREBASE_SERVICE_ACCOUNT_PATH is not configured."
    )


def _firebase_error(exception_type):
    if exception_type in (firebase_auth.ExpiredIdTokenError, firebase_auth.CertificateFetchError):
        return exception_type("safe test diagnostic", ValueError("safe cause"))
    return exception_type("safe test diagnostic")
