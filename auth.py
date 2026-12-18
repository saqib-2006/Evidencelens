import hashlib
import os
import re
import secrets
import sqlite3
import time
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, field_validator


DATABASE = Path(os.environ.get("EVIDENCELENS_AUTH_DB", Path(__file__).with_name("evidencelens-auth.sqlite3")))
PASSWORD_ITERATIONS = 600_000
SESSION_SECONDS = 8 * 60 * 60
DUMMY_SALT = bytes(16)
router = APIRouter(tags=["Authentication"])
bearer = HTTPBearer(auto_error=False)


class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=40)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("username")
    @classmethod
    def normalize_username(cls, value: str) -> str:
        if not re.fullmatch(r"[a-zA-Z0-9_.-]+", value):
            raise ValueError("Use only letters, numbers, underscores, dots, and hyphens")
        return value.lower()


class Account(BaseModel):
    username: str


class SessionToken(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int = SESSION_SECONDS


@contextmanager
def database():
    with closing(sqlite3.connect(DATABASE)) as connection, connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY,
                username TEXT UNIQUE NOT NULL,
                salt BLOB NOT NULL,
                password_hash BLOB NOT NULL
            )
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                token_hash BLOB PRIMARY KEY NOT NULL,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                expires_at INTEGER NOT NULL
            )
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY NOT NULL,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                filename TEXT NOT NULL,
                pages INTEGER NOT NULL,
                chunks TEXT NOT NULL,
                chunk_pages TEXT NOT NULL,
                pdf BLOB NOT NULL
            )
        """)
        yield connection


def hash_password(password: str, salt: bytes) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS)


def hash_token(token: str) -> bytes:
    return hashlib.sha256(token.encode("utf-8")).digest()


def unauthorized(detail: str) -> HTTPException:
    return HTTPException(status_code=401, detail=detail, headers={"WWW-Authenticate": "Bearer"})


@router.post("/signup", response_model=Account, status_code=201)
def signup(credentials: Credentials):
    salt = secrets.token_bytes(16)
    password_hash = hash_password(credentials.password, salt)
    with database() as connection:
        inserted = connection.execute(
            "INSERT INTO users (username, salt, password_hash) VALUES (?, ?, ?) "
            "ON CONFLICT(username) DO NOTHING",
            (credentials.username, salt, password_hash),
        )
        if inserted.rowcount == 0:
            raise HTTPException(status_code=409, detail="Username already exists")
    return Account(username=credentials.username)


@router.post("/login", response_model=SessionToken)
def login(credentials: Credentials):
    with database() as connection:
        user = connection.execute(
            "SELECT id, salt, password_hash FROM users WHERE username = ?",
            (credentials.username,),
        ).fetchone()
    candidate = hash_password(credentials.password, user[1] if user else DUMMY_SALT)
    expected = user[2] if user else bytes(32)
    if not secrets.compare_digest(candidate, expected) or user is None:
        raise unauthorized("Invalid username or password")

    token = secrets.token_urlsafe(32)
    now = int(time.time())
    with database() as connection:
        connection.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,))
        connection.execute(
            "INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
            (hash_token(token), user[0], now + SESSION_SECONDS),
        )
    return SessionToken(access_token=token)


def require_session(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
    if credentials is None or not re.fullmatch(r"[A-Za-z0-9_-]{43}", credentials.credentials):
        raise unauthorized("A valid session token is required")
    with database() as connection:
        session = connection.execute(
            "SELECT user_id FROM sessions WHERE token_hash = ? AND expires_at > ?",
            (hash_token(credentials.credentials), int(time.time())),
        ).fetchone()
    if session is None:
        raise unauthorized("Invalid or expired session token")
    return session[0]
