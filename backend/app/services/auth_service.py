import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.database.models import AuthToken, User


class AuthServiceError(Exception):
    pass


class EmailAlreadyRegisteredError(AuthServiceError):
    pass


class InvalidCredentialsError(AuthServiceError):
    pass


@dataclass
class UserRecord:
    id: int
    email: str
    name: str
    created_at: datetime


@dataclass
class AuthResult:
    token: str
    user: UserRecord


def _hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=2**14,
        r=8,
        p=1,
        dklen=64,
    )
    return f"scrypt$16384$8$1${salt.hex()}${derived.hex()}"


def _verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt_hex, hash_hex = stored.split("$")
        if scheme != "scrypt":
            return False
        derived = hashlib.scrypt(
            password.encode("utf-8"),
            salt=bytes.fromhex(salt_hex),
            n=int(n),
            r=int(r),
            p=int(p),
            dklen=len(bytes.fromhex(hash_hex)),
        )
        return hmac.compare_digest(derived.hex(), hash_hex)
    except Exception:
        return False


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


class AuthService:
    def __init__(
        self,
        session_factory: sessionmaker[Session],
        token_ttl_days: int = 30,
    ) -> None:
        self._session_factory = session_factory
        self._token_ttl = timedelta(days=token_ttl_days)

    @staticmethod
    def _to_record(user: User) -> UserRecord:
        return UserRecord(
            id=user.id,
            email=user.email,
            name=user.name,
            created_at=user.created_at,
        )

    def register(self, email: str, name: str, password: str) -> AuthResult:
        normalized_email = email.strip().lower()
        with self._session_factory() as session:
            existing = session.scalar(
                select(User).where(User.email == normalized_email)
            )
            if existing is not None:
                raise EmailAlreadyRegisteredError(
                    "An account with this email already exists"
                )
            user = User(
                email=normalized_email,
                name=name.strip(),
                password_hash=_hash_password(password),
            )
            session.add(user)
            session.commit()
            session.refresh(user)
            record = self._to_record(user)
            token = self._issue_token_in_session(session, user.id)
            session.commit()
            return AuthResult(token=token, user=record)

    def login(self, email: str, password: str) -> AuthResult:
        normalized_email = email.strip().lower()
        with self._session_factory() as session:
            user = session.scalar(
                select(User).where(User.email == normalized_email)
            )
            if user is None or not _verify_password(password, user.password_hash):
                raise InvalidCredentialsError("Invalid email or password")
            record = self._to_record(user)
            token = self._issue_token_in_session(session, user.id)
            session.commit()
            return AuthResult(token=token, user=record)

    def _issue_token_in_session(self, session: Session, user_id: int) -> str:
        now = datetime.now(timezone.utc)
        # Prune expired tokens opportunistically.
        expired = session.scalars(
            select(AuthToken).where(AuthToken.expires_at < now)
        ).all()
        for token_row in expired:
            session.delete(token_row)

        token = secrets.token_urlsafe(32)
        session.add(
            AuthToken(
                user_id=user_id,
                token_hash=_hash_token(token),
                expires_at=now + self._token_ttl,
            )
        )
        return token

    def get_user_by_token(self, token: str | None) -> UserRecord | None:
        if not token:
            return None
        token_hash = _hash_token(token)
        with self._session_factory() as session:
            token_row = session.scalar(
                select(AuthToken).where(AuthToken.token_hash == token_hash)
            )
            if token_row is None:
                return None
            if _as_utc(token_row.expires_at) <= datetime.now(timezone.utc):
                session.delete(token_row)
                session.commit()
                return None
            user = session.get(User, token_row.user_id)
            return self._to_record(user) if user is not None else None

    def revoke_token(self, token: str | None) -> None:
        if not token:
            return
        with self._session_factory() as session:
            token_row = session.scalar(
                select(AuthToken).where(
                    AuthToken.token_hash == _hash_token(token)
                )
            )
            if token_row is not None:
                session.delete(token_row)
                session.commit()

    def update_profile(self, user_id: int, name: str) -> UserRecord:
        with self._session_factory() as session:
            user = session.get(User, user_id)
            if user is None:
                raise InvalidCredentialsError("User not found")
            user.name = name.strip()
            session.commit()
            session.refresh(user)
            return self._to_record(user)
