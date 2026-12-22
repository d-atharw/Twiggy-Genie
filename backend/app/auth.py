
import os

from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.models import User


JWT_SECRET = os.getenv("JWT_SECRET", "")
JWT_ALGORITHM = "HS256"
JWT_ISSUER = "twiggy-genie"

if len(JWT_SECRET) < 32:
    raise RuntimeError(
        "Configure a strong JWT_SECRET in your .env file"
    )


password_hasher = PasswordHash.recommended()

bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(
    password: str,
    hashed_password: str
) -> bool:
    return password_hasher.verify(
        password,
        hashed_password
    )


def create_access_token(user_id: str) -> str:
    now = datetime.now(timezone.utc)

    payload = {
        "sub": user_id,
        "iss": JWT_ISSUER,
        "iat": now,
        "exp": now + timedelta(hours=24)
    }

    return jwt.encode(
        payload,
        JWT_SECRET,
        algorithm=JWT_ALGORITHM
    )


def unauthorized():
    return HTTPException(
        status_code=401,
        detail="Invalid or expired access token",
        headers={"WWW-Authenticate": "Bearer"}
    )


def authenticate_token(
    token: str,
    db: Session
) -> User:

    try:
        payload = jwt.decode(
            token,
            JWT_SECRET,
            algorithms=[JWT_ALGORITHM],
            issuer=JWT_ISSUER,
            options={
                "require": ["sub", "iss", "iat", "exp"]
            }
        )

        user_id = payload["sub"]

        if not isinstance(user_id, str):
            raise unauthorized()

    except jwt.InvalidTokenError:
        raise unauthorized()

    user = db.get(User, user_id)

    if user is None:
        raise unauthorized()

    return user


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(
        bearer_scheme
    ),
    db: Session = Depends(get_db)
) -> User:

    if credentials is None:
        raise unauthorized()

    return authenticate_token(
        credentials.credentials,
        db
    )
