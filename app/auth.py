import hashlib
import hmac
import secrets
import smtplib
import time
from email.message import EmailMessage
from typing import Literal
from urllib.parse import urlparse

from fastapi import APIRouter, BackgroundTasks, Cookie, HTTPException, Request, Response
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token
from pydantic import BaseModel, Field

from . import config, database

router = APIRouter(prefix="/api/auth")
SESSION_SECONDS = 7 * 24 * 3600
EMAIL = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
attempts: dict[str, list[float]] = {}


def limit(request: Request, action: str, most: int = 10, seconds: int = 300):
    """Simple in-memory limit per IP address, to slow down password guessing."""
    key = f"{action}:{request.client.host if request.client else ''}"
    now = time.time()
    recent = [t for t in attempts.get(key, []) if now - t < seconds]
    if len(recent) >= most:
        raise HTTPException(429, "Too many attempts. Wait a few minutes.")
    attempts[key] = recent + [now]


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    key = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"{salt.hex()}${key.hex()}"


def check_password(password: str, stored: str | None) -> bool:
    if not stored:
        return False
    salt, key = stored.split("$")
    test = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1)
    return hmac.compare_digest(test.hex(), key)


def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def start_session(response: Response, user_id: int):
    token = secrets.token_urlsafe(32)
    with database.connect() as db:
        db.execute("DELETE FROM sessions WHERE expires < ?", (int(time.time()),))
        db.execute("INSERT INTO sessions VALUES (?,?,?)",
                   (digest(token), user_id, int(time.time()) + SESSION_SECONDS))
    response.set_cookie("session", token, max_age=SESSION_SECONDS, httponly=True,
                        samesite="lax", secure=config.SECURE_COOKIES)


def current_user(session: str | None = Cookie(default=None)):
    if session:
        with database.connect() as db:
            user = db.execute(
                "SELECT u.* FROM users u JOIN sessions s ON s.user_id = u.id "
                "WHERE s.token = ? AND s.expires > ?",
                (digest(session), int(time.time()))).fetchone()
        if user:
            return user
    raise HTTPException(401, "Please log in.")


def public(user) -> dict:
    return {"name": user["name"], "email": user["email"], "role": user["role"] or "candidate",
            "recruiter": bool(user["is_recruiter"])}


Role = Literal["recruiter", "candidate"]


def check_role(user, chosen: str | None):
    """An account logs in only with the role it was registered with."""
    if not chosen:
        return
    saved = user["role"] or ("recruiter" if user["is_recruiter"] else None)
    if saved and saved != chosen:
        raise HTTPException(403, f'This account was registered as "{saved}", not "{chosen}". '
                                 f'Please select "{saved}" to log in.')
    with database.connect() as db:
        db.execute("UPDATE users SET role = ? WHERE id = ?", (chosen, user["id"]))


class Signup(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    email: str = Field(pattern=EMAIL, max_length=200)
    password: str = Field(min_length=8, max_length=128)
    role: Role = "candidate"


class Login(BaseModel):
    email: str = Field(max_length=200)
    password: str = Field(max_length=128)
    role: Role | None = None


class Forgot(BaseModel):
    email: str = Field(pattern=EMAIL, max_length=200)


class Reset(BaseModel):
    token: str = Field(max_length=200)
    password: str = Field(min_length=8, max_length=128)


class Google(BaseModel):
    credential: str = Field(max_length=5000)
    role: Role | None = None


@router.get("/config")
def public_config():
    return {"google_client_id": config.GOOGLE_CLIENT_ID}


@router.post("/signup")
def signup(data: Signup, request: Request, response: Response):
    limit(request, "signup")
    email = data.email.strip().lower()
    with database.connect() as db:
        if db.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
            raise HTTPException(409, "Email is already registered")
        user_id = db.execute("INSERT INTO users (name, email, password, role) VALUES (?,?,?,?)",
                             (data.name.strip(), email, hash_password(data.password), data.role)).lastrowid
    start_session(response, user_id)
    return {"ok": True}


@router.post("/login")
def login(data: Login, request: Request, response: Response):
    limit(request, "login")
    with database.connect() as db:
        user = db.execute("SELECT * FROM users WHERE email = ?",
                          (data.email.strip().lower(),)).fetchone()
    if not user or not check_password(data.password, user["password"]):
        raise HTTPException(401, "Email or password is not correct.")
    check_role(user, data.role)
    start_session(response, user["id"])
    return {"ok": True}


@router.post("/google")
def google_login(data: Google, request: Request, response: Response):
    limit(request, "google")
    if not config.GOOGLE_CLIENT_ID:
        raise HTTPException(400, "Google login is not set up.")
    try:
        info = id_token.verify_oauth2_token(
            data.credential, google_requests.Request(), config.GOOGLE_CLIENT_ID)
    except Exception:
        raise HTTPException(401, "Google sign-in could not be checked.")
    if not info.get("email_verified"):
        raise HTTPException(401, "Your Google email is not verified.")
    email = info["email"].lower()
    with database.connect() as db:
        user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if not user:
            user_id = db.execute(
                "INSERT INTO users (name, email, google_sub, verified, role) VALUES (?,?,?,1,?)",
                (info.get("name") or email, email, info["sub"], data.role or "candidate")).lastrowid
        else:
            user_id = user["id"]
            check_role(user, data.role)
            if not user["verified"]:
                # Someone may have signed up with this email without owning it:
                # remove that password, its sessions and its recruiter access.
                db.execute("UPDATE users SET password = NULL, is_recruiter = 0 WHERE id = ?", (user_id,))
                db.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
                db.execute("DELETE FROM scans WHERE user_id = ?", (user_id,))
            db.execute("UPDATE users SET google_sub = ?, verified = 1 WHERE id = ?",
                       (info["sub"], user_id))
    start_session(response, user_id)
    return {"ok": True}


def site_url(request: Request) -> str:
    """On your own computer, use the address the site is really running on (any port)."""
    local = ("localhost", "127.0.0.1")
    if urlparse(config.APP_URL).hostname in local and request.url.hostname in local:
        return str(request.base_url).rstrip("/")
    return config.APP_URL


def send_reset(email: str, link: str):
    if not config.SMTP_HOST:
        print(f"\n[password reset] {email}: {link}\n")
        return
    message = EmailMessage()
    message["Subject"] = "Reset your KRISHIV ATS password"
    message["From"] = config.MAIL_FROM
    message["To"] = email
    message.set_content(f"Open this link within 30 minutes to set a new password:\n{link}")
    with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=20) as server:
        server.starttls()
        server.login(config.SMTP_USER, config.SMTP_PASSWORD)
        server.send_message(message)


@router.post("/forgot")
def forgot(data: Forgot, request: Request, tasks: BackgroundTasks):
    limit(request, "forgot", most=5)
    with database.connect() as db:
        user = db.execute("SELECT * FROM users WHERE email = ?",
                          (data.email.strip().lower(),)).fetchone()
        if user:
            token = secrets.token_urlsafe(32)
            db.execute("DELETE FROM resets WHERE user_id = ?", (user["id"],))
            db.execute("INSERT INTO resets VALUES (?,?,?)",
                       (digest(token), user["id"], int(time.time()) + 1800))
            tasks.add_task(send_reset, user["email"], f"{site_url(request)}/reset.html#{token}")
    return {"message": "If an account exists, a reset link has been sent."}


class Token(BaseModel):
    token: str = Field(max_length=200)


@router.post("/reset-check")
def reset_check(data: Token, request: Request):
    limit(request, "reset-check", most=30)
    with database.connect() as db:
        row = db.execute("SELECT 1 FROM resets WHERE token = ? AND expires > ?",
                         (digest(data.token), int(time.time()))).fetchone()
    return {"valid": bool(row)}


@router.post("/reset")
def reset(data: Reset, request: Request):
    limit(request, "reset")
    with database.connect() as db:
        row = db.execute("SELECT * FROM resets WHERE token = ? AND expires > ?",
                         (digest(data.token), int(time.time()))).fetchone()
        if not row:
            raise HTTPException(400, "This reset link is no longer valid. Ask for a new one.")
        db.execute("UPDATE users SET password = ?, verified = 1 WHERE id = ?",
                   (hash_password(data.password), row["user_id"]))
        db.execute("DELETE FROM resets WHERE user_id = ?", (row["user_id"],))
        db.execute("DELETE FROM sessions WHERE user_id = ?", (row["user_id"],))
    return {"message": "Password changed. You can log in now."}


@router.get("/me")
def me(session: str | None = Cookie(default=None)):
    return public(current_user(session))


@router.post("/logout")
def logout(response: Response, session: str | None = Cookie(default=None)):
    if session:
        with database.connect() as db:
            db.execute("DELETE FROM sessions WHERE token = ?", (digest(session),))
    response.delete_cookie("session")
    return {"ok": True}
