"""Sign-up, sign-in and the two roles: customers book visits, the team reviews them."""
import hashlib
import hmac
import os
import re
import secrets
import time
from datetime import timedelta
from typing import Annotated, Any, Literal

import psycopg.errors
from fastapi import APIRouter, Cookie, Depends, HTTPException, Response
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app import config
from app.db import postgres

COOKIE = "visitsure_session"
SESSION_DAYS = 7
MAX_FAILURES, FAILURE_WINDOW = 8, 15 * 60
failures: dict[str, list[float]] = {}  # email -> times of recent wrong passwords

router = APIRouter(prefix="/api/auth")


# --- Passwords ---------------------------------------------------------------

def hash_password(password: str, salt: bytes | None = None) -> str:
    """scrypt is slow on purpose, so stolen hashes are expensive to guess."""
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"{salt.hex()}${digest.hex()}"


def password_matches(password: str, stored: str) -> bool:
    salt = bytes.fromhex(stored.split("$")[0])
    return hmac.compare_digest(hash_password(password, salt), stored)


NOBODY = hash_password(secrets.token_hex())  # checked when the email is unknown, so both cases take equally long


# --- Who is signed in ----------------------------------------------------------

def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def current_user(visitsure_session: Annotated[str | None, Cookie()] = None) -> dict[str, Any]:
    with config.use_workspace("live"):
        user = visitsure_session and postgres.fetch_one(
            """SELECT u.id, u.email, u.name, u.role, u.customer_id FROM sessions s JOIN users u ON u.id = s.user_id
               WHERE s.token_hash = :t AND s.expires_at > now()""", t=_token_hash(visitsure_session))
    if not user:
        raise HTTPException(401, "Please sign in")
    return user


def team_member(user: Annotated[dict[str, Any], Depends(current_user)]) -> dict[str, Any]:
    if user["role"] != "team":
        raise HTTPException(403, "Only the VisitSure team can do this")
    return user


def customer(user: Annotated[dict[str, Any], Depends(current_user)]) -> dict[str, Any]:
    if user["role"] != "customer":
        raise HTTPException(403, "This page is for customers")
    return user


def _sign_in(user: dict[str, Any], response: Response) -> dict[str, Any]:
    token = secrets.token_urlsafe(32)
    postgres.execute("DELETE FROM sessions WHERE expires_at < now()")
    postgres.execute("INSERT INTO sessions VALUES (:t, :u, :e)", t=_token_hash(token), u=user["id"],
                     e=config.now() + timedelta(days=SESSION_DAYS))
    # HttpOnly hides the cookie from scripts; SameSite stops other websites from using it.
    response.set_cookie(COOKIE, token, max_age=SESSION_DAYS * 86400, httponly=True, samesite="lax",
                        secure=os.getenv("COOKIE_SECURE", "false") == "true")
    return {key: user[key] for key in ("email", "name", "role")}


# --- Requests --------------------------------------------------------------------

def clean_phone(value: str) -> str:
    digits = re.sub(r"[\s-]", "", value)
    if not re.fullmatch(r"\+?\d{10,13}", digits):
        raise ValueError("Enter a phone number with 10 to 13 digits")
    return digits


class Login(BaseModel):
    email: str = Field(max_length=200)
    password: str = Field(max_length=200)

    @field_validator("email")
    @classmethod
    def check_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("Enter a valid email address")
        return value


class SignUp(Login):
    name: str = Field(max_length=80)
    phone: str = Field(max_length=20)
    language: Literal["en", "hi"] = "en"

    _phone = field_validator("phone")(clean_phone)

    @field_validator("name")
    @classmethod
    def check_name(cls, value: str) -> str:
        if len(value.strip()) < 2:
            raise ValueError("Enter your name")
        return value.strip()

    @field_validator("password")
    @classmethod
    def check_password(cls, value: str) -> str:
        if len(value) < 8:
            raise ValueError("Use a password with at least 8 characters")
        return value


@router.post("/signup", status_code=201)
def sign_up(form: SignUp, response: Response) -> dict[str, Any]:
    """Anyone can become a customer. Team accounts are never created here."""
    with config.use_workspace("live"):
        try:
            with postgres.get_engine().begin() as conn:
                customer_id = conn.execute(
                    text("INSERT INTO customers (name, phone, language) VALUES (:n, :p, :l) RETURNING id"),
                    {"n": form.name, "p": form.phone, "l": form.language}).scalar_one()
                user = dict(conn.execute(
                    text("""INSERT INTO users (email, name, password_hash, role, customer_id)
                            VALUES (:e, :n, :h, 'customer', :c) RETURNING id, email, name, role"""),
                    {"e": form.email, "n": form.name, "h": hash_password(form.password), "c": customer_id}).mappings().one())
        except IntegrityError as error:
            if isinstance(error.orig, psycopg.errors.UniqueViolation):
                raise HTTPException(409, "An account with this email or phone number already exists") from None
            raise
        return _sign_in(user, response)


@router.post("/login")
def log_in(form: Login, response: Response) -> dict[str, Any]:
    recent = [t for t in failures.get(form.email, []) if t > time.time() - FAILURE_WINDOW]
    if len(recent) >= MAX_FAILURES:
        raise HTTPException(429, "Too many wrong passwords. Try again in 15 minutes.")
    with config.use_workspace("live"):
        user = postgres.fetch_one("SELECT * FROM users WHERE email = :e", e=form.email)
        if not password_matches(form.password, user["password_hash"] if user else NOBODY) or not user:
            failures[form.email] = [*recent, time.time()]
            raise HTTPException(401, "The email or password is wrong")
        failures.pop(form.email, None)
        return _sign_in(user, response)


@router.post("/logout")
def log_out(response: Response, visitsure_session: Annotated[str | None, Cookie()] = None) -> dict[str, str]:
    if visitsure_session:
        with config.use_workspace("live"):
            postgres.execute("DELETE FROM sessions WHERE token_hash = :t", t=_token_hash(visitsure_session))
    response.delete_cookie(COOKIE)
    return {"status": "ok"}


@router.get("/me")
def me(visitsure_session: Annotated[str | None, Cookie()] = None) -> dict[str, Any] | None:
    """Who is signed in, or null. The page asks this first, so being signed out is not an error."""
    try:
        user = current_user(visitsure_session)
    except HTTPException:
        return None
    return {key: user[key] for key in ("email", "name", "role")}


def save_team_account(email: str, password: str) -> None:
    """The team account comes from TEAM_EMAIL and TEAM_PASSWORD, so changing .env changes the password."""
    email = email.strip().lower()
    row = postgres.fetch_one("SELECT password_hash FROM users WHERE email = :e AND role = 'team'", e=email)
    if row and password_matches(password, row["password_hash"]):
        return
    postgres.execute("DELETE FROM sessions WHERE user_id IN (SELECT id FROM users WHERE email = :e)", e=email)
    postgres.execute("""INSERT INTO users (email, name, password_hash, role) VALUES (:e, 'VisitSure team', :h, 'team')
                        ON CONFLICT (email) DO UPDATE SET password_hash = :h WHERE users.role = 'team'""",
                     e=email, h=hash_password(password))
