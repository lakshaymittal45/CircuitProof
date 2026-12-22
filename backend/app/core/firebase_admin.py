"""Secure, single-instance Firebase Admin SDK initialization."""

from __future__ import annotations

import logging
from pathlib import Path
from threading import RLock

import firebase_admin
from firebase_admin import credentials
from firebase_admin.exceptions import FirebaseError
from google.auth.exceptions import GoogleAuthError

from app.core.config import get_settings

logger = logging.getLogger(__name__)
EXPECTED_FIREBASE_PROJECT_ID = "circuitproof"
_initialization_lock = RLock()


class FirebaseAdminConfigurationError(RuntimeError):
    """Firebase Admin cannot be initialized with the current configuration."""


def get_firebase_app() -> firebase_admin.App:
    """Return the default Firebase app, initializing it from the configured file once."""
    settings = get_settings()
    project_id = settings.firebase_project_id.strip()
    if project_id != EXPECTED_FIREBASE_PROJECT_ID:
        raise FirebaseAdminConfigurationError(
            "FIREBASE_PROJECT_ID must be set to circuitproof."
        )

    configured_path = settings.firebase_service_account_path.strip()
    if not configured_path:
        raise FirebaseAdminConfigurationError(
            "FIREBASE_SERVICE_ACCOUNT_PATH is not configured. Set it to the absolute path "
            "of the Firebase Admin service-account JSON file."
        )

    credential_path = Path(configured_path).expanduser()
    if not credential_path.is_absolute():
        raise FirebaseAdminConfigurationError(
            "FIREBASE_SERVICE_ACCOUNT_PATH must be an absolute file path."
        )
    if not credential_path.is_file():
        raise FirebaseAdminConfigurationError(
            "The Firebase Admin service-account file was not found at the configured path."
        )

    with _initialization_lock:
        try:
            app = firebase_admin.get_app()
        except ValueError:
            app = None

        if app is not None:
            if app.project_id != EXPECTED_FIREBASE_PROJECT_ID:
                raise FirebaseAdminConfigurationError(
                    "The existing Firebase Admin app is configured for a different project."
                )
            return app

        try:
            certificate = credentials.Certificate(str(credential_path))
        except (FirebaseError, GoogleAuthError, OSError, TypeError, ValueError) as exc:
            _log_configuration_error(exc, settings.app_env)
            raise FirebaseAdminConfigurationError(
                "Firebase Admin could not load the service-account file. Verify that it is "
                "valid JSON credentials for circuitproof."
            ) from exc

        if certificate.project_id != EXPECTED_FIREBASE_PROJECT_ID:
            raise FirebaseAdminConfigurationError(
                "The Firebase Admin service-account file belongs to a different project."
            )

        try:
            return firebase_admin.initialize_app(
                certificate, {"projectId": EXPECTED_FIREBASE_PROJECT_ID}
            )
        except ValueError as exc:
            # Another Firebase integration may have initialized the default app first.
            try:
                app = firebase_admin.get_app()
            except ValueError:
                _log_configuration_error(exc, settings.app_env)
                raise FirebaseAdminConfigurationError(
                    "Firebase Admin could not initialize its default app."
                ) from exc
            if app.project_id != EXPECTED_FIREBASE_PROJECT_ID:
                raise FirebaseAdminConfigurationError(
                    "The existing Firebase Admin app is configured for a different project."
                ) from exc
            return app


def _log_configuration_error(exc: Exception, app_env: str) -> None:
    if app_env.lower() == "development":
        logger.warning(
            "Firebase Admin initialization failed (%s): %s",
            type(exc).__name__,
            "Credential loading or SDK initialization failed; verify the file and project configuration.",
        )
