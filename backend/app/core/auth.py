"""Firebase bearer-token authentication and local user synchronization."""

from __future__ import annotations

from datetime import datetime, timezone
import logging
import re
import secrets
import hashlib
from typing import Any

from fastapi import Depends, Header, HTTPException
from firebase_admin import auth as firebase_auth
from firebase_admin.exceptions import FirebaseError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.firebase_admin import (
    FirebaseAdminConfigurationError,
    get_firebase_app,
)
from app.database.session import get_db
from app.models.db_models import User

logger = logging.getLogger(__name__)


def _safe_diagnostic(message: str, id_token: str | None = None) -> str:
    if id_token:
        message = message.replace(id_token, "[redacted token]")
    message = re.sub(
        r"-----BEGIN PRIVATE KEY-----.*?-----END PRIVATE KEY-----",
        "[redacted private key]",
        message,
        flags=re.DOTALL,
    )
    message = re.sub(
        r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b",
        "[redacted token]",
        message,
    )
    return message[:500]


def _log_verification_error(exc: Exception, id_token: str, app_env: str) -> None:
    if app_env.lower() == "development":
        logger.warning(
            "Firebase ID token verification failed (%s): %s",
            type(exc).__name__,
            _safe_diagnostic(str(exc), id_token),
        )


def verify_firebase_id_token(id_token: str) -> dict[str, Any]:
    settings = get_settings()
    try:
        firebase_app = get_firebase_app()
    except FirebaseAdminConfigurationError as exc:
        if settings.app_env.lower() == "development":
            logger.warning(
                "Firebase Admin configuration error (%s): %s",
                type(exc).__name__,
                _safe_diagnostic(str(exc)),
            )
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    try:
        return firebase_auth.verify_id_token(
            id_token,
            app=firebase_app,
            check_revoked=settings.firebase_check_revoked_tokens,
        )
    except firebase_auth.ExpiredIdTokenError as exc:
        _log_verification_error(exc, id_token, settings.app_env)
        raise HTTPException(status_code=401, detail="Firebase ID token has expired.") from exc
    except firebase_auth.RevokedIdTokenError as exc:
        _log_verification_error(exc, id_token, settings.app_env)
        raise HTTPException(status_code=401, detail="Firebase ID token has been revoked.") from exc
    except firebase_auth.UserDisabledError as exc:
        _log_verification_error(exc, id_token, settings.app_env)
        raise HTTPException(status_code=403, detail="This Firebase account is disabled.") from exc
    except firebase_auth.InvalidIdTokenError as exc:
        _log_verification_error(exc, id_token, settings.app_env)
        raise HTTPException(status_code=401, detail="Firebase ID token is invalid.") from exc
    except firebase_auth.CertificateFetchError as exc:
        _log_verification_error(exc, id_token, settings.app_env)
        raise HTTPException(
            status_code=503,
            detail="Firebase token verification is temporarily unavailable.",
        ) from exc
    except FirebaseError as exc:
        _log_verification_error(exc, id_token, settings.app_env)
        raise HTTPException(
            status_code=503,
            detail="Firebase token verification is temporarily unavailable.",
        ) from exc


def _sync_firebase_user(claims: dict[str, Any], db: Session) -> User:
    uid = str(claims.get("uid") or claims.get("sub") or "").strip()
    if not uid:
        raise HTTPException(status_code=401, detail="Firebase identity claim is missing.")

    raw_email = claims.get("email")
    email_verified = claims.get("email_verified") is True
    verified_email = (
        str(raw_email).strip().lower()
        if email_verified and isinstance(raw_email, str) and raw_email.strip()
        else None
    )
    raw_name = claims.get("name")
    name = str(raw_name).strip()[:255] if isinstance(raw_name, str) else ""
    picture = claims.get("picture")
    picture_url = str(picture).strip()[:512] if isinstance(picture, str) and picture else None
    firebase_claims = claims.get("firebase")
    provider = (
        str(firebase_claims.get("sign_in_provider") or "firebase")[:32]
        if isinstance(firebase_claims, dict)
        else "firebase"
    )

    user = db.query(User).filter(User.firebase_uid == uid).first()
    if user is None and verified_email:
        user = db.query(User).filter(User.email == verified_email).first()
        if user is not None and user.firebase_uid not in (None, uid):
            raise HTTPException(
                status_code=409,
                detail="This verified email is already linked to another Firebase account.",
            )

    if user is None:
        email = verified_email or f"{uid}@firebase.circuitproof.local"
        if db.query(User).filter(User.email == email).first() is not None:
            raise HTTPException(
                status_code=409,
                detail="This email is already associated with another CircuitProof account.",
            )
        user = User(
            firebase_uid=uid,
            email=email,
            full_name=name or "Engineer",
            auth_provider=provider,
            avatar_url=picture_url,
            is_active=True,
        )
        db.add(user)
    else:
        if verified_email and verified_email != user.email:
            email_owner = db.query(User).filter(User.email == verified_email).first()
            if email_owner is not None and email_owner.id != user.id:
                raise HTTPException(
                    status_code=409,
                    detail="This verified email is already associated with another CircuitProof account.",
                )
            user.email = verified_email
        user.firebase_uid = uid
        user.full_name = name or user.full_name
        user.auth_provider = provider
        user.avatar_url = picture_url or user.avatar_url

    if not user.is_active:
        raise HTTPException(status_code=403, detail="This CircuitProof account is disabled.")

    user.last_login_at = datetime.now(timezone.utc)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        concurrent_user = db.query(User).filter(User.firebase_uid == uid).first()
        if concurrent_user is None:
            raise HTTPException(
                status_code=409,
                detail="This Firebase account could not be linked to a CircuitProof profile.",
            ) from None
        user = concurrent_user
    db.refresh(user)
    return user


def current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="Bearer authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    id_token = authorization[7:].strip()
    if not id_token:
        raise HTTPException(
            status_code=401,
            detail="Bearer authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return _sync_firebase_user(verify_firebase_id_token(id_token), db)


def hash_password(password: str, salt: str | None = None) -> tuple[str, str]:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.scrypt(
        password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1
    ).hex()
    return salt, digest
