from __future__ import annotations

import ast
import hashlib
import hmac
import inspect
import json
import os
import re
import shutil
import smtplib
import ssl
import sys
import traceback
import unicodedata
import uuid
from datetime import timedelta
from email.message import EmailMessage
from pathlib import Path
from typing import Any, Optional
from urllib.parse import quote

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session


# ============================================================
# PATHS AND ENVIRONMENT
# ============================================================

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

load_dotenv(BASE_DIR / ".env")

try:
    import backend.analyzer as analyzer_module
    from backend.analyzer import (
        RULESET_VERSION,
        _reconcile_skills,
        evaluate_resume,
        evaluate_resumes_batch,
        extract_text_from_file,
        generate_interview_questions,
        sanitize_interview_questions,
    )
    from backend.auth import (
        create_access_token,
        decode_access_token,
        hash_password,
        verify_password,
    )
    from backend.database import (
        Base,
        engine,
        ensure_interview_questions_column,
        get_db,
    )
    from backend.interview_questions import generate_jd_questions
    from backend.models import ResumeScan, User
except ImportError:
    import analyzer as analyzer_module
    from analyzer import (
        RULESET_VERSION,
        _reconcile_skills,
        evaluate_resume,
        evaluate_resumes_batch,
        extract_text_from_file,
        generate_interview_questions,
        sanitize_interview_questions,
    )
    from auth import (
        create_access_token,
        decode_access_token,
        hash_password,
        verify_password,
    )
    from database import (
        Base,
        engine,
        ensure_interview_questions_column,
        get_db,
    )
    from interview_questions import generate_jd_questions
    from models import ResumeScan, User


FRONTEND_HTML = PROJECT_ROOT / "frontend" / "index.html"

GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "").strip()

PASSWORD_RESET_EXPIRE_MINUTES = 30

USED_RESET_JTIS: set[str] = set()

UPLOAD_DIR = str(BASE_DIR / "uploads" / "resumes")
os.makedirs(UPLOAD_DIR, exist_ok=True)

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}

MAX_UPLOAD_SIZE = 10 * 1024 * 1024

Base.metadata.create_all(bind=engine)
ensure_interview_questions_column(engine)


# ============================================================
# FASTAPI APP
# ============================================================

app = FastAPI(title="Resume ATS Screening API")

_cors_env = [
    origin.strip()
    for origin in os.getenv("CORS_ALLOW_ORIGINS", "").split(",")
    if origin.strip()
]
_allow_origins = _cors_env or ["*"]
_allow_credentials = False if _allow_origins == ["*"] else True

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allow_origins,
    allow_credentials=_allow_credentials,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# REQUEST MODELS
# ============================================================

class SignupRequest(BaseModel):
    full_name: str
    email: EmailStr
    password: str
    role: str = "recruiter"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str
    role: Optional[str] = None


class GoogleLoginRequest(BaseModel):
    credential: str
    role: str = "recruiter"


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str


# ============================================================
# GENERAL VALIDATION
# ============================================================

def validate_threshold(pass_threshold: int) -> None:
    if not 0 <= pass_threshold <= 100:
        raise HTTPException(
            status_code=400,
            detail="Pass threshold must be between 0 and 100.",
        )


def validate_jd_text(jd_text: str) -> str:
    cleaned = (jd_text or "").strip()

    if not cleaned:
        raise HTTPException(
            status_code=400,
            detail="Provide job description text or upload a JD file.",
        )

    if len(cleaned) < 20:
        raise HTTPException(
            status_code=400,
            detail="The job description is too short. Please provide the complete job description.",
        )

    return cleaned


def call_with_supported_arguments(function, **kwargs):
    """Pass only arguments supported by the installed analyzer function."""
    try:
        signature = inspect.signature(function)
        parameters = signature.parameters

        accepts_kwargs = any(
            parameter.kind == inspect.Parameter.VAR_KEYWORD
            for parameter in parameters.values()
        )

        if accepts_kwargs:
            return function(**kwargs)

        supported = {
            key: value
            for key, value in kwargs.items()
            if key in parameters
        }

        return function(**supported)
    except (TypeError, ValueError):
        return function(**kwargs)


def call_resume_analyzer(
    resume_text: str,
    jd_text: str,
    filename: str,
    pass_threshold: int,
) -> dict:
    result = call_with_supported_arguments(
        evaluate_resume,
        resume_text=resume_text,
        jd_text=jd_text,
        filename=filename,
        threshold=pass_threshold,
    )

    if not isinstance(result, dict):
        raise ValueError("Resume analyzer returned an invalid result.")

    return result


def call_batch_analyzer(
    resumes: list[dict],
    jd_text: str,
    pass_threshold: int,
) -> list[dict]:
    results = call_with_supported_arguments(
        evaluate_resumes_batch,
        resumes=resumes,
        jd_text=jd_text,
        threshold=pass_threshold,
    )

    if not isinstance(results, list):
        raise ValueError("Bulk analyzer did not return a list of results.")

    if len(results) != len(resumes):
        raise ValueError(
            "Bulk analyzer returned a different number of results than uploaded resumes."
        )

    return results


# ============================================================
# SKILL RECONCILIATION & SANITIZATION
# ============================================================

_PROSE_NOISE_WORDS = frozenset({
    "stays", "stay", "compatible", "supportable", "across", "applications",
    "systems", "remediation", "analyses", "analysis", "ensure", "ensuring",
    "responsible", "ability", "familiarity", "delivering", "maintaining",
    "building", "supporting", "working", "including", "notifications",
    "information", "services", "solutions", "platform",
})


def _flatten_skill_values(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, (list, tuple, set)):
        out: list[str] = []
        for item in value:
            out.extend(_flatten_skill_values(item))
        return out

    text = str(value).strip()
    if not text:
        return []

    if (text.startswith("[") and text.endswith("]")) or (text.startswith("(") and text.endswith(")")):
        for loader in (ast.literal_eval, json.loads):
            try:
                candidate = text.replace("'", '"') if loader is json.loads else text
                parsed = loader(candidate)
                if isinstance(parsed, (list, tuple, set)):
                    return _flatten_skill_values(list(parsed))
            except Exception:
                continue
        text = text[1:-1]

    return [text]


def _is_structural_skill_noise(label: str, lookup: dict[str, str]) -> bool:
    cleaned = re.sub(r"\s+", " ", label.strip(" \t\r\n\"'`[]()-–—")).lower()
    if not cleaned:
        return True
    if cleaned in lookup:
        return False
    if re.search(r"[!?;:]", cleaned) or (cleaned.endswith(".") and len(cleaned.split()) >= 2):
        return True
    if len(cleaned) > 40:
        return True
    words = re.findall(r"[a-z0-9+#.]+", cleaned)
    if not words or len(words) > 4:
        return True
    if any(w in _PROSE_NOISE_WORDS for w in words):
        return True
    if len(cleaned) <= 2 and cleaned not in lookup:
        return True
    return False


def sanitize_skill_items(raw_items: Any, lookup: Optional[dict[str, str]] = None) -> list[str]:
    alias_lookup = lookup or _build_default_alias_lookup()
    cleaned: list[str] = []
    seen: set[str] = set()

    for token in _flatten_skill_values(raw_items):
        label = re.sub(r"\s+", " ", str(token).strip(" \t\r\n\"'`[]()-–—"))
        if not label or _is_structural_skill_noise(label, alias_lookup):
            continue
        key = re.sub(r"[^a-z0-9+#]+", "", label.lower())
        if not key or key in seen:
            continue
        seen.add(key)
        cleaned.append(label)

    return cleaned


def _build_default_alias_lookup() -> dict[str, str]:
    lookup: dict[str, str] = {}
    for attr_name in (
        "SKILL_ALIAS_LOOKUP",
        "ALIAS_LOOKUP",
        "SKILL_ALIASES",
        "CANONICAL_SKILL_ALIASES",
    ):
        candidate = getattr(analyzer_module, attr_name, None)
        if isinstance(candidate, dict):
            for k, v in candidate.items():
                key = str(k).strip().lower()
                val = str(k).strip() if isinstance(v, (list, tuple, set)) else str(v).strip()
                if key and val:
                    lookup.setdefault(key, val)
    return lookup


def reconcile_result_skills(result: dict) -> tuple[list[str], list[str]]:
    alias_lookup = _build_default_alias_lookup()
    raw_matched = sanitize_skill_items(result.get("matched_skills", []) or [], alias_lookup)
    raw_missing = sanitize_skill_items(
        list(result.get("missing_skills", []) or [])
        + list(result.get("missing_mandatory_skills", []) or []),
        alias_lookup,
    )

    sig = inspect.signature(_reconcile_skills)
    positional_params = [
        p for p in sig.parameters.values()
        if p.kind in (
            inspect.Parameter.POSITIONAL_ONLY,
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
        )
    ]

    if len(positional_params) >= 3:
        matched, missing = _reconcile_skills(raw_matched, raw_missing, alias_lookup)
    else:
        matched, missing = _reconcile_skills(raw_matched, raw_missing)

    matched_list = sanitize_skill_items(matched, alias_lookup)
    matched_set = {item.lower() for item in matched_list}
    missing_list = [
        item for item in sanitize_skill_items(missing, alias_lookup)
        if item.lower() not in matched_set
    ]

    dedup_matched = {m.lower(): m for m in matched_list}
    dedup_missing = {m.lower(): m for m in missing_list if m.lower() not in dedup_matched}
    return sorted(dedup_matched.values()), sorted(dedup_missing.values())


# ============================================================
# INTERVIEW QUESTION HELPERS
# ============================================================

def _normalize_question_item(
    item: Any,
    default_difficulty: str,
) -> Optional[dict[str, str]]:
    if isinstance(item, str):
        q_text = item.strip()
        if not q_text:
            return None
        return {
            "difficulty": default_difficulty,
            "skill": "General",
            "question": q_text,
        }

    if isinstance(item, dict):
        q_text = str(item.get("question") or item.get("q") or "").strip()
        if not q_text:
            return None

        diff = str(item.get("difficulty") or default_difficulty).strip() or default_difficulty
        skill = str(item.get("skill") or item.get("topic") or "General").strip() or "General"

        return {
            "difficulty": diff,
            "skill": skill,
            "question": q_text,
        }

    return None


def _merge_question_buckets(
    primary: dict[str, list[dict[str, str]]],
    jd_items: list[dict[str, str]],
) -> dict[str, list[dict[str, str]]]:
    buckets: dict[str, list[dict[str, str]]] = {
        "basic": [],
        "intermediate": [],
        "advanced": [],
    }
    seen_questions: set[str] = set()

    level_defaults = {
        "basic": "Easy",
        "intermediate": "Medium",
        "advanced": "Hard",
    }

    for level in ("basic", "intermediate", "advanced"):
        raw_list = primary.get(level) if isinstance(primary, dict) else []
        if not isinstance(raw_list, list):
            continue

        for raw_item in raw_list:
            norm = _normalize_question_item(raw_item, level_defaults[level])
            if not norm:
                continue
            key = norm["question"].casefold()
            if key not in seen_questions:
                seen_questions.add(key)
                buckets[level].append(norm)

    for raw_item in jd_items:
        norm = _normalize_question_item(raw_item, "Easy")
        if not norm:
            continue
        key = norm["question"].casefold()
        if key in seen_questions:
            continue
        seen_questions.add(key)

        diff_lower = norm["difficulty"].lower()
        if diff_lower in {"hard", "advanced"}:
            norm["difficulty"] = "Hard"
            buckets["advanced"].append(norm)
        elif diff_lower in {"medium", "midum", "intermediate"}:
            norm["difficulty"] = "Medium"
            buckets["intermediate"].append(norm)
        else:
            norm["difficulty"] = "Easy"
            buckets["basic"].append(norm)

    return buckets


def _has_any_questions(questions: Any) -> bool:
    if not isinstance(questions, dict):
        return False
    return any(
        isinstance(questions.get(level), list) and len(questions.get(level)) > 0
        for level in ("basic", "intermediate", "advanced")
    )


def _safe_generate_interview_questions(
    resume_text: str,
    jd_text: str,
    matched_skills: Optional[list] = None,
    missing_skills: Optional[list] = None,
    job_title: str = "Target Role",
) -> dict[str, list[dict[str, str]]]:
    sanitized_analyzer: dict[str, list[dict[str, str]]] = {
        "basic": [],
        "intermediate": [],
        "advanced": [],
    }
    matched_skills = matched_skills or []
    missing_skills = missing_skills or []

    try:
        raw_questions = call_with_supported_arguments(
            generate_interview_questions,
            resume_text=resume_text,
            jd_text=jd_text,
            job_title=job_title,
            matched_skills=matched_skills,
            missing_skills=missing_skills,
        )
        cleaned = sanitize_interview_questions(raw_questions)
        if isinstance(cleaned, dict):
            for level in ("basic", "intermediate", "advanced"):
                items = cleaned.get(level)
                if not isinstance(items, list):
                    continue
                default = (
                    "Easy"
                    if level == "basic"
                    else "Medium"
                    if level == "intermediate"
                    else "Hard"
                )
                for item in items:
                    norm = _normalize_question_item(item, default)
                    if norm:
                        sanitized_analyzer[level].append(norm)
    except Exception as exc:
        print("INTERVIEW QUESTIONS WARNING:", repr(exc))

    jd_questions = []
    try:
        jd_questions = call_with_supported_arguments(
            generate_jd_questions,
            job_description=jd_text or "",
            prioritized_skills=list(missing_skills) + list(matched_skills),
        )
        if not isinstance(jd_questions, list):
            jd_questions = []
    except Exception as exc:
        print("JD QUESTION BANK WARNING:", repr(exc))

    return _merge_question_buckets(sanitized_analyzer, jd_questions)


def ensure_scan_has_questions(
    scan_record: ResumeScan,
    db: Session,
    resume_text_fallback: Optional[str] = None,
    *,
    persist: bool = False,
) -> dict[str, list[dict[str, str]]]:
    existing_raw = sanitize_interview_questions(scan_record.interview_questions)
    existing_norm: dict[str, list[dict[str, str]]] = {
        "basic": [],
        "intermediate": [],
        "advanced": [],
    }

    if isinstance(existing_raw, dict):
        for level in ("basic", "intermediate", "advanced"):
            items = existing_raw.get(level)
            if isinstance(items, list):
                default = (
                    "Easy"
                    if level == "basic"
                    else "Medium"
                    if level == "intermediate"
                    else "Hard"
                )
                for item in items:
                    norm = _normalize_question_item(item, default)
                    if norm:
                        existing_norm[level].append(norm)

    if _has_any_questions(existing_norm) and not persist:
        return existing_norm

    jd_items = []
    try:
        jd_items = call_with_supported_arguments(
            generate_jd_questions,
            job_description=scan_record.jd_text or "",
            prioritized_skills=list(scan_record.missing_skills or []) + list(scan_record.matched_skills or []),
        )
        if not isinstance(jd_items, list):
            jd_items = []
    except Exception:
        jd_items = []

    merged = _merge_question_buckets(existing_norm, jd_items)

    if _has_any_questions(merged):
        if persist and merged != existing_norm:
            scan_record.interview_questions = merged
            db.commit()
            db.refresh(scan_record)
        return merged

    resume_text = (resume_text_fallback or "").strip()
    if (
        not resume_text
        and scan_record.resume_file_path
        and os.path.exists(scan_record.resume_file_path)
    ):
        try:
            resume_text = extract_text_from_file(scan_record.resume_file_path).strip()
        except Exception:
            resume_text = ""

    if not resume_text:
        matched = ", ".join(scan_record.matched_skills or [])
        missing = ", ".join(scan_record.missing_skills or [])
        resume_text = (
            f"Candidate: {scan_record.candidate_name or 'Candidate'}\n"
            f"Target Role: {scan_record.job_title or 'Target Role'}\n"
            f"Experience: {scan_record.experience_summary or 'Not specified'}\n"
            f"Matched Skills: {matched or 'None'}\n"
            f"Missing Skills: {missing or 'None'}\n"
            f"Summary: {scan_record.ai_feedback or ''}"
        )

    generated = _safe_generate_interview_questions(
        resume_text=resume_text,
        jd_text=scan_record.jd_text or "",
        matched_skills=scan_record.matched_skills or [],
        missing_skills=scan_record.missing_skills or [],
        job_title=scan_record.job_title or "Target Role",
    )

    if persist:
        scan_record.interview_questions = generated
        db.commit()
        db.refresh(scan_record)

    return generated


# ============================================================
# AUTHENTICATION
# ============================================================

def get_current_user(
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="Missing or invalid Authorization header",
        )

    token = authorization.split(" ", 1)[1].strip()
    payload = decode_access_token(token)

    if (
        not payload
        or "user_id" not in payload
        or payload.get("purpose") == "password_reset"
    ):
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    user = db.query(User).filter(User.id == payload["user_id"]).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")

    return user


# ============================================================
# FILE UPLOAD HELPERS
# ============================================================

def save_uploaded_file(upload_file: UploadFile, folder: str) -> str:
    ext = os.path.splitext(upload_file.filename or "")[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: PDF, DOCX, TXT",
        )

    unique_name = f"{uuid.uuid4().hex}{ext}"
    file_path = os.path.join(folder, unique_name)

    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(upload_file.file, buffer)

        if os.path.getsize(file_path) == 0:
            os.remove(file_path)
            raise HTTPException(status_code=400, detail="Uploaded file is empty.")

        if os.path.getsize(file_path) > MAX_UPLOAD_SIZE:
            os.remove(file_path)
            raise HTTPException(
                status_code=413,
                detail="File size exceeds the 10 MB limit.",
            )

        return file_path
    except HTTPException:
        raise
    except Exception:
        if os.path.exists(file_path):
            os.remove(file_path)
        raise


def extract_uploaded_text(file_path: str) -> str:
    try:
        text = extract_text_from_file(file_path)
        if not text or not text.strip():
            raise ValueError("Could not extract readable text from the uploaded file.")
        return text.strip()
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=f"File text extraction failed: {str(exc)}",
        )


# ============================================================
# FINGERPRINT AND CACHE HELPERS (HISTORY-INDEPENDENT)
# ============================================================

def _normalize_text_for_fingerprint(text: str) -> str:
    norm = unicodedata.normalize("NFKC", str(text or "")).lower()
    return re.sub(r"\s+", " ", norm).strip()


def compute_scan_fingerprint(
    resume_text: str,
    jd_text: str,
    ruleset_version: str = RULESET_VERSION,
    threshold: int = 70,
) -> str:
    norm_resume = _normalize_text_for_fingerprint(resume_text)
    norm_jd = _normalize_text_for_fingerprint(jd_text)
    payload = (
        f"{norm_jd}\n<|DOC_SEP|>\n{norm_resume}"
        f"\n<|THRESHOLD|>\n{int(threshold)}"
        f"\n<|RULESET|>\n{ruleset_version}"
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def cleanup_resume_file_if_unused(file_path: Optional[str], db: Session) -> None:
    if not file_path:
        return

    still_referenced = (
        db.query(ResumeScan)
        .filter(ResumeScan.resume_file_path == file_path)
        .first()
        is not None
    )

    if not still_referenced and os.path.exists(file_path):
        try:
            os.remove(file_path)
        except OSError:
            pass


def classify_candidate_tier(score: int, pass_threshold: int) -> str:
    medium_floor = max(0, pass_threshold - 20)
    if score >= pass_threshold:
        return "Strong"
    if score >= medium_floor:
        return "Medium"
    return "Weak"


def find_cached_scan(
    db: Session,
    user_id: int,
    final_jd_text: str,
    fingerprint: str,
    file_text_cache: dict[str, str],
    *,
    bypass_cache: bool = False,
    threshold: int = 70,
) -> Optional[ResumeScan]:
    if bypass_cache:
        return None

    norm_target_jd = _normalize_text_for_fingerprint(final_jd_text)

    previous_scans = (
        db.query(ResumeScan)
        .filter(ResumeScan.user_id == user_id)
        .order_by(ResumeScan.id.desc())
        .limit(100)
        .all()
    )

    for previous in previous_scans:
        stored_version = getattr(previous, "ruleset_version", None)
        if stored_version and stored_version != RULESET_VERSION:
            continue

        if getattr(previous, "threshold_used", None) is not None and int(previous.threshold_used) != int(threshold):
            continue

        if _normalize_text_for_fingerprint(previous.jd_text or "") != norm_target_jd:
            continue

        path = previous.resume_file_path
        if not path or not os.path.exists(path):
            continue

        try:
            if path not in file_text_cache:
                file_text_cache[path] = extract_text_from_file(path)

            previous_fingerprint = compute_scan_fingerprint(
                file_text_cache[path],
                previous.jd_text or "",
                ruleset_version=RULESET_VERSION,
                threshold=int(threshold),
            )
            if previous_fingerprint == fingerprint:
                return previous
        except Exception:
            continue

    return None


# ============================================================
# SCAN RECORD BUILDERS
# ============================================================

def build_scan_record_from_result(
    result: dict,
    user_id: int,
    resume_path: str,
    final_jd_text: str,
    pass_threshold: int,
    interview_questions: Optional[dict[str, list[dict[str, str]]]] = None,
) -> ResumeScan:
    if not isinstance(result, dict):
        raise ValueError("Analyzer returned an invalid result.")

    matched_skills, missing_skills = reconcile_result_skills(result)

    if result.get("match_score") is not None:
        try:
            score = int(round(float(result["match_score"])))
        except (ValueError, TypeError):
            score = 0
    else:
        all_reqs = result.get("all_requirements")
        matched_set = {s.lower() for s in matched_skills}
        if isinstance(all_reqs, list) and len(all_reqs) > 0:
            req_set = {str(r).strip().lower() for r in all_reqs if str(r).strip()}
            score = int(round((len(matched_set & req_set) / len(req_set)) * 100.0)) if req_set else 0
        else:
            score = 0

    score = max(0, min(100, score))
    effective_threshold = max(0, min(100, int(pass_threshold)))
    status_label = "PASS" if score >= effective_threshold else "REJECT"

    questions = sanitize_interview_questions(
        interview_questions
        if interview_questions is not None
        else result.get("interview_questions")
    )

    feedback = (
        result.get("ai_feedback")
        or result.get("recruiter_summary")
        or ""
    ).strip()
    extra_notes: list[str] = []
    if result.get("missing_mandatory_skills") and "mandatory gaps:" not in feedback.lower():
        extra_notes.append("Mandatory gaps: " + ", ".join(result["missing_mandatory_skills"]))
    if result.get("missing_preferred_skills") and "preferred gaps:" not in feedback.lower():
        extra_notes.append("Preferred gaps: " + ", ".join(result["missing_preferred_skills"]))
    if result.get("other_requirements") and "degree/tenure" not in feedback.lower():
        extra_notes.append("Role/degree/tenure checks: " + ", ".join(result["other_requirements"]))
    if result.get("jd_warnings") and "jd warnings:" not in feedback.lower():
        extra_notes.append("JD warnings: " + "; ".join(result["jd_warnings"]))
    if result.get("low_jd_coverage") and "low jd coverage" not in feedback.lower():
        cov = result.get("jd_coverage", 0.0)
        extra_notes.append(f"Low JD coverage ({cov}); review unmapped requirements manually")
    if result.get("adjacent_skills") and "adjacent overlap" not in feedback.lower():
        adj_parts = [
            f"{k} (via {', '.join(v)})"
            for k, v in result["adjacent_skills"].items()
            if v
        ]
        if adj_parts:
            extra_notes.append("Adjacent overlap: " + ", ".join(adj_parts))
    if extra_notes:
        feedback = f"{feedback} ({' | '.join(extra_notes)})".strip() if feedback else " | ".join(extra_notes)

    record_kwargs: dict[str, Any] = {
        "user_id": user_id,
        "candidate_name": result.get("candidate_name") or "Unknown Candidate",
        "job_title": result.get("job_title") or "Target Role",
        "resume_file_path": resume_path,
        "jd_text": final_jd_text,
        "match_score": score,
        "threshold_used": effective_threshold,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "experience_summary": result.get("experience_summary", ""),
        "status": status_label,
        "ai_feedback": feedback,
        "interview_questions": questions,
    }
    if hasattr(ResumeScan, "ruleset_version"):
        record_kwargs["ruleset_version"] = RULESET_VERSION

    return ResumeScan(**record_kwargs)


def build_scan_record_from_cache(
    cached_scan: ResumeScan,
    user_id: int,
    resume_path: str,
    final_jd_text: str,
    pass_threshold: int,
    db: Optional[Session] = None,
    resume_text: Optional[str] = None,
    role: str = "recruiter",
) -> ResumeScan:
    cached_matched, cached_missing = reconcile_result_skills({
        "matched_skills": cached_scan.matched_skills or [],
        "missing_skills": cached_scan.missing_skills or [],
    })

    if cached_matched or cached_missing:
        score = max(0, min(100, int(round(float(cached_scan.match_score or 0)))))
        status_label = "PASS" if score >= max(0, min(100, int(pass_threshold))) else "REJECT"
        if role == "recruiter":
            questions = sanitize_interview_questions(cached_scan.interview_questions)
            if not _has_any_questions(questions):
                questions = _safe_generate_interview_questions(
                    resume_text=resume_text or "",
                    jd_text=final_jd_text,
                    matched_skills=cached_matched,
                    missing_skills=cached_missing,
                    job_title=cached_scan.job_title or "Target Role",
                )
        else:
            questions = {"basic": [], "intermediate": [], "advanced": []}

        record_kwargs: dict[str, Any] = {
            "user_id": user_id,
            "candidate_name": cached_scan.candidate_name or "Unknown Candidate",
            "job_title": cached_scan.job_title or "Target Role",
            "resume_file_path": resume_path,
            "jd_text": final_jd_text,
            "match_score": score,
            "threshold_used": max(0, min(100, int(pass_threshold))),
            "matched_skills": cached_matched,
            "missing_skills": cached_missing,
            "experience_summary": cached_scan.experience_summary or "",
            "status": status_label,
            "ai_feedback": cached_scan.ai_feedback or "",
            "interview_questions": questions,
        }
        if hasattr(ResumeScan, "ruleset_version"):
            record_kwargs["ruleset_version"] = RULESET_VERSION
        return ResumeScan(**record_kwargs)

    if not resume_text:
        source_path = resume_path if os.path.exists(resume_path) else cached_scan.resume_file_path
        if not source_path or not os.path.exists(source_path):
            raise ValueError("Original resume is unavailable for re-screening.")
        resume_text = extract_uploaded_text(source_path)

    result = call_resume_analyzer(
        resume_text=resume_text,
        jd_text=final_jd_text,
        filename=os.path.basename(resume_path),
        pass_threshold=pass_threshold,
    )
    matched, missing = reconcile_result_skills(result)
    result["matched_skills"] = matched
    result["missing_skills"] = missing

    questions = (
        _safe_generate_interview_questions(
            resume_text=resume_text,
            jd_text=final_jd_text,
            matched_skills=matched,
            missing_skills=missing,
            job_title=result.get("job_title", "Target Role"),
        )
        if role == "recruiter"
        else {"basic": [], "intermediate": [], "advanced": []}
    )

    return build_scan_record_from_result(
        result=result,
        user_id=user_id,
        resume_path=resume_path,
        final_jd_text=final_jd_text,
        pass_threshold=pass_threshold,
        interview_questions=questions,
    )


# ============================================================
# RESPONSE SERIALIZATION
# ============================================================

def serialize_scan_response(
    scan_record: ResumeScan,
    pass_threshold: Optional[int] = None,
    filename: Optional[str] = None,
    questions_override: Optional[dict[str, list[dict[str, str]]]] = None,
    *,
    role: str = "recruiter",
) -> dict:
    matched_skills, missing_skills = reconcile_result_skills({
        "matched_skills": scan_record.matched_skills or [],
        "missing_skills": scan_record.missing_skills or [],
    })

    raw_threshold = (
        scan_record.threshold_used
        if pass_threshold is None and getattr(scan_record, "threshold_used", None) is not None
        else (70 if pass_threshold is None else pass_threshold)
    )
    try:
        threshold = max(0, min(100, int(raw_threshold)))
    except (TypeError, ValueError):
        threshold = 70

    try:
        score = int(round(float(scan_record.match_score or 0)))
    except (TypeError, ValueError):
        score = 0
    score = max(0, min(100, score))

    if role != "recruiter":
        questions = {"basic": [], "intermediate": [], "advanced": []}
    elif questions_override is not None:
        questions = sanitize_interview_questions(questions_override)
    else:
        questions = sanitize_interview_questions(scan_record.interview_questions)

    payload = {
        "id": scan_record.id,
        "candidate_name": scan_record.candidate_name,
        "job_title": scan_record.job_title,
        "match_score": score,
        "threshold_used": threshold,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "experience_summary": scan_record.experience_summary,
        "status": "PASS" if score >= threshold else "REJECT",
        "tier": classify_candidate_tier(score, threshold),
        "ai_feedback": scan_record.ai_feedback,
        "interview_questions": questions,
        "ruleset_version": getattr(scan_record, "ruleset_version", RULESET_VERSION),
        "created_at": (
            scan_record.created_at.isoformat()
            if scan_record.created_at
            else None
        ),
    }

    if filename is not None:
        payload["filename"] = filename

    return payload


# ============================================================
# ROOT & AUTH ROUTES
# ============================================================

@app.get("/")
def root():
    if FRONTEND_HTML.exists():
        return FileResponse(FRONTEND_HTML)
    return {"status": "ok", "message": "Resume ATS backend is running"}


@app.post("/signup")
def signup(req: SignupRequest, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == str(req.email).lower()).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email is already registered")

    role = req.role.lower() if req.role.lower() in {"recruiter", "candidate"} else "recruiter"

    new_user = User(
        full_name=req.full_name.strip(),
        email=str(req.email).lower().strip(),
        password_hash=hash_password(req.password),
        role=role,
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    token = create_access_token({"user_id": new_user.id, "role": new_user.role})

    return {
        "message": "Account created successfully",
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": new_user.id,
            "full_name": new_user.full_name,
            "email": new_user.email,
            "role": new_user.role,
        },
    }


@app.post("/login")
def login(req: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == str(req.email).lower().strip()).first()
    if not user or not verify_password(req.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    if req.role:
        selected_role = req.role.strip().lower()
        registered_role = (user.role or "").strip().lower()
        if registered_role and selected_role != registered_role:
            raise HTTPException(
                status_code=403,
                detail=(
                    f'This account was registered as "{registered_role}", '
                    f'not "{selected_role}". Please select '
                    f'"{registered_role}" to log in.'
                ),
            )

    token = create_access_token({"user_id": user.id, "role": user.role})

    return {
        "message": "Login successful",
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "role": user.role,
        },
    }


def _password_reset_mail_settings():
    required = {
        "SMTP_HOST": os.getenv("SMTP_HOST", "").strip(),
        "SMTP_PORT": os.getenv("SMTP_PORT", "").strip(),
        "SMTP_USERNAME": os.getenv("SMTP_USERNAME", "").strip(),
        "SMTP_PASSWORD": os.getenv("SMTP_PASSWORD", "").replace(" ", "").strip(),
        "SMTP_FROM_EMAIL": os.getenv("SMTP_FROM_EMAIL", "").strip(),
    }
    if not all(required.values()):
        return None
    try:
        required["SMTP_PORT"] = int(required["SMTP_PORT"])
    except ValueError:
        return None
    return required


def _send_via_starttls(settings: dict, message: EmailMessage) -> None:
    context = ssl.create_default_context()
    with smtplib.SMTP(settings["SMTP_HOST"], settings["SMTP_PORT"], timeout=15) as smtp:
        smtp.ehlo()
        smtp.starttls(context=context)
        smtp.ehlo()
        smtp.login(settings["SMTP_USERNAME"], settings["SMTP_PASSWORD"])
        smtp.send_message(message)


def _send_via_ssl(settings: dict, message: EmailMessage, ssl_port: int = 465) -> None:
    context = ssl.create_default_context()
    with smtplib.SMTP_SSL(
        settings["SMTP_HOST"],
        ssl_port,
        timeout=15,
        context=context,
    ) as smtp:
        smtp.ehlo()
        smtp.login(settings["SMTP_USERNAME"], settings["SMTP_PASSWORD"])
        smtp.send_message(message)


def _send_password_reset_email(recipient: str, reset_url: str) -> None:
    settings = _password_reset_mail_settings()
    if not settings:
        raise HTTPException(
            status_code=503,
            detail=(
                "Password reset email is not configured. "
                "Set SMTP_HOST, SMTP_PORT, SMTP_USERNAME, "
                "SMTP_PASSWORD, and SMTP_FROM_EMAIL in backend/.env."
            ),
        )

    message = EmailMessage()
    message["Subject"] = "Reset your Resume ATS password"
    message["From"] = settings["SMTP_FROM_EMAIL"]
    message["To"] = recipient
    message.set_content(
        "We received a request to reset your Resume ATS password.\n\n"
        f"Open this link within {PASSWORD_RESET_EXPIRE_MINUTES} minutes "
        "to choose a new password:\n"
        f"{reset_url}\n\n"
        "If you did not request this, you can ignore this email."
    )

    use_ssl_explicitly = os.getenv("SMTP_USE_SSL", "").strip().lower() in {"1", "true", "yes"}

    try:
        if use_ssl_explicitly or settings["SMTP_PORT"] == 465:
            _send_via_ssl(settings, message, ssl_port=settings["SMTP_PORT"])
        else:
            try:
                _send_via_starttls(settings, message)
            except (OSError, smtplib.SMTPException) as exc:
                print("SMTP STARTTLS failed:", repr(exc), "Retrying with SMTP_SSL on port 465.")
                _send_via_ssl(settings, message, ssl_port=465)
    except (OSError, smtplib.SMTPException) as exc:
        print("SMTP ERROR:", repr(exc))
        traceback.print_exc()
        raise HTTPException(
            status_code=502,
            detail="Could not send the password reset email. Check the SMTP settings.",
        ) from exc


@app.post("/auth/forgot-password")
def forgot_password(req: ForgotPasswordRequest, db: Session = Depends(get_db)):
    if not _password_reset_mail_settings():
        raise HTTPException(
            status_code=503,
            detail=(
                "Password reset email is not configured. "
                "Set SMTP_HOST, SMTP_PORT, SMTP_USERNAME, "
                "SMTP_PASSWORD, and SMTP_FROM_EMAIL in backend/.env."
            ),
        )

    email = str(req.email).lower().strip()
    user = db.query(User).filter(User.email == email).first()

    if user:
        password_fingerprint = hashlib.sha256(user.password_hash.encode("utf-8")).hexdigest()
        unique_jti = uuid.uuid4().hex
        reset_token = create_access_token(
            {
                "purpose": "password_reset",
                "jti": unique_jti,
                "nonce": uuid.uuid4().hex,
                "user_id": user.id,
                "password_fingerprint": password_fingerprint,
            },
            expires_delta=timedelta(minutes=PASSWORD_RESET_EXPIRE_MINUTES),
        )
        frontend_url = os.getenv("PASSWORD_RESET_URL", "http://127.0.0.1:8001/").strip()
        reset_url = f"{frontend_url}#reset_token={quote(reset_token)}"
        _send_password_reset_email(user.email, reset_url)

    return {
        "message": (
            "If an account exists for that email, "
            "a password reset link has been sent."
        )
    }


@app.post("/auth/reset-password")
def reset_password(req: ResetPasswordRequest, db: Session = Depends(get_db)):
    password_bytes = req.new_password.encode("utf-8")
    if len(password_bytes) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters long.")
    if len(password_bytes) > 72:
        raise HTTPException(status_code=400, detail="Password must be no more than 72 UTF-8 bytes.")

    payload = decode_access_token(req.token)
    if not payload or payload.get("purpose") != "password_reset":
        raise HTTPException(status_code=400, detail="This reset link is invalid or expired. Request a new one.")

    jti = payload.get("jti")
    if not jti or jti in USED_RESET_JTIS:
        raise HTTPException(status_code=400, detail="This reset link has already been used. Request a new one.")

    user = db.query(User).filter(User.id == payload.get("user_id")).first()
    if not user:
        raise HTTPException(status_code=400, detail="This reset link is invalid or expired. Request a new one.")

    old_password_hash = user.password_hash
    expected_fingerprint = hashlib.sha256(old_password_hash.encode("utf-8")).hexdigest()
    supplied_fingerprint = payload.get("password_fingerprint", "")

    if not hmac.compare_digest(expected_fingerprint, supplied_fingerprint):
        raise HTTPException(status_code=400, detail="This reset link has already been used. Request a new one.")

    updated = (
        db.query(User)
        .filter(User.id == user.id, User.password_hash == old_password_hash)
        .update(
            {User.password_hash: hash_password(req.new_password)},
            synchronize_session=False,
        )
    )
    if updated != 1:
        raise HTTPException(status_code=400, detail="This reset link has already been used. Request a new one.")

    db.commit()
    USED_RESET_JTIS.add(jti)

    return {
        "message": "Password reset successfully. You can now log in with your new password."
    }


@app.post("/auth/google")
def auth_google(req: GoogleLoginRequest, db: Session = Depends(get_db)):
    if not GOOGLE_CLIENT_ID:
        raise HTTPException(status_code=500, detail="GOOGLE_CLIENT_ID is not configured on the server")

    try:
        id_info = id_token.verify_oauth2_token(
            req.credential,
            google_requests.Request(),
            GOOGLE_CLIENT_ID,
        )
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired Google token")

    email = (id_info.get("email") or "").lower().strip()
    if not email or not id_info.get("email_verified", False):
        raise HTTPException(status_code=401, detail="Google account email is not verified")

    full_name = (id_info.get("name") or email.split("@")[0]).strip()
    role = req.role.lower() if req.role.lower() in {"recruiter", "candidate"} else "recruiter"

    user = db.query(User).filter(User.email == email).first()
    if not user:
        user = User(
            full_name=full_name,
            email=email,
            password_hash=hash_password(uuid.uuid4().hex),
            role=role,
        )
        db.add(user)
        db.commit()
        db.refresh(user)

    token = create_access_token({"user_id": user.id, "role": user.role})

    return {
        "message": "Google login successful",
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "role": user.role,
        },
    }


# ============================================================
# SINGLE RESUME SCREENING
# ============================================================

@app.post("/scan-resume")
def scan_resume(
    resume_file: UploadFile = File(...),
    jd_text: Optional[str] = Form(default=None),
    jd_file: Optional[UploadFile] = File(default=None),
    pass_threshold: int = Form(default=70),
    bypass_cache: bool = Form(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    jd_temp_path: Optional[str] = None
    resume_path: Optional[str] = None
    scan_saved = False

    validate_threshold(pass_threshold)

    try:
        final_jd_text = (jd_text or "").strip()

        if not final_jd_text and jd_file and jd_file.filename:
            jd_temp_path = save_uploaded_file(jd_file, UPLOAD_DIR)
            final_jd_text = extract_uploaded_text(jd_temp_path)

        final_jd_text = validate_jd_text(final_jd_text)

        resume_path = save_uploaded_file(resume_file, UPLOAD_DIR)
        resume_text = extract_uploaded_text(resume_path)

        fingerprint = compute_scan_fingerprint(
            resume_text,
            final_jd_text,
            ruleset_version=RULESET_VERSION,
            threshold=pass_threshold,
        )
        file_text_cache = {resume_path: resume_text}

        cached_scan = find_cached_scan(
            db,
            current_user.id,
            final_jd_text,
            fingerprint,
            file_text_cache,
            bypass_cache=bypass_cache,
            threshold=pass_threshold,
        )

        if cached_scan:
            scan_record = build_scan_record_from_cache(
                cached_scan=cached_scan,
                user_id=current_user.id,
                resume_path=resume_path,
                final_jd_text=final_jd_text,
                pass_threshold=pass_threshold,
                db=db,
                resume_text=resume_text,
                role=current_user.role or "recruiter",
            )
        else:
            result = call_resume_analyzer(
                resume_text=resume_text,
                jd_text=final_jd_text,
                filename=resume_file.filename or "resume",
                pass_threshold=pass_threshold,
            )

            matched, missing = reconcile_result_skills(result)
            result["matched_skills"] = matched
            result["missing_skills"] = missing

            questions = (
                _safe_generate_interview_questions(
                    resume_text=resume_text,
                    jd_text=final_jd_text,
                    matched_skills=matched,
                    missing_skills=missing,
                    job_title=result.get("job_title", "Target Role"),
                )
                if current_user.role == "recruiter"
                else {"basic": [], "intermediate": [], "advanced": []}
            )

            scan_record = build_scan_record_from_result(
                result=result,
                user_id=current_user.id,
                resume_path=resume_path,
                final_jd_text=final_jd_text,
                pass_threshold=pass_threshold,
                interview_questions=questions,
            )

        db.add(scan_record)
        db.commit()
        db.refresh(scan_record)
        scan_saved = True

        return serialize_scan_response(
            scan_record,
            pass_threshold,
            filename=resume_file.filename,
            role=current_user.role or "recruiter",
        )
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"Resume screening failed: {str(exc)}",
        ) from exc
    finally:
        if jd_temp_path and os.path.exists(jd_temp_path):
            try:
                os.remove(jd_temp_path)
            except OSError:
                pass
        if not scan_saved:
            cleanup_resume_file_if_unused(resume_path, db)


# ============================================================
# BULK RESUME SCREENING
# ============================================================

@app.post("/scan-resumes/bulk")
def scan_resumes_bulk(
    resume_files: list[UploadFile] = File(...),
    jd_text: Optional[str] = Form(default=None),
    jd_file: Optional[UploadFile] = File(default=None),
    pass_threshold: int = Form(default=70),
    bypass_cache: bool = Form(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    validate_threshold(pass_threshold)

    if not resume_files:
        raise HTTPException(status_code=400, detail="Upload at least one resume file")

    jd_temp_path: Optional[str] = None

    try:
        final_jd_text = (jd_text or "").strip()

        if not final_jd_text and jd_file and jd_file.filename:
            jd_temp_path = save_uploaded_file(jd_file, UPLOAD_DIR)
            final_jd_text = extract_uploaded_text(jd_temp_path)

        final_jd_text = validate_jd_text(final_jd_text)

        grouped: dict[str, list[dict]] = {"Strong": [], "Medium": [], "Weak": []}
        errors = []
        file_text_cache: dict[str, str] = {}
        pending_batch_entries = []
        staged_records: list[tuple[ResumeScan, str]] = []

        for upload in resume_files:
            resume_path = None
            try:
                resume_path = save_uploaded_file(upload, UPLOAD_DIR)
                resume_text = extract_uploaded_text(resume_path)
                file_text_cache[resume_path] = resume_text

                fingerprint = compute_scan_fingerprint(
                    resume_text,
                    final_jd_text,
                    ruleset_version=RULESET_VERSION,
                    threshold=pass_threshold,
                )
                cached_scan = find_cached_scan(
                    db,
                    current_user.id,
                    final_jd_text,
                    fingerprint,
                    file_text_cache,
                    bypass_cache=bypass_cache,
                    threshold=pass_threshold,
                )

                entry = {
                    "filename": upload.filename or "unknown",
                    "resume_path": resume_path,
                    "resume_text": resume_text,
                }

                if cached_scan:
                    scan_record = build_scan_record_from_cache(
                        cached_scan=cached_scan,
                        user_id=current_user.id,
                        resume_path=resume_path,
                        final_jd_text=final_jd_text,
                        pass_threshold=pass_threshold,
                        db=db,
                        resume_text=resume_text,
                        role=current_user.role or "recruiter",
                    )
                    db.add(scan_record)
                    staged_records.append((scan_record, entry["filename"]))
                else:
                    pending_batch_entries.append(entry)
            except HTTPException as exc:
                cleanup_resume_file_if_unused(resume_path, db)
                errors.append({"filename": upload.filename or "unknown", "error": exc.detail})
            except Exception as exc:
                cleanup_resume_file_if_unused(resume_path, db)
                errors.append({"filename": upload.filename or "unknown", "error": str(exc)})

        if pending_batch_entries:
            analyzer_inputs = [
                {"filename": entry["filename"], "resume_text": entry["resume_text"]}
                for entry in pending_batch_entries
            ]

            batch_results = call_batch_analyzer(
                resumes=analyzer_inputs,
                jd_text=final_jd_text,
                pass_threshold=pass_threshold,
            )

            for entry, result in zip(pending_batch_entries, batch_results):
                try:
                    if not isinstance(result, dict):
                        raise ValueError("Analyzer returned an invalid result.")
                    if result.get("error"):
                        raise ValueError(str(result["error"]))

                    matched, missing = reconcile_result_skills(result)
                    result["matched_skills"] = matched
                    result["missing_skills"] = missing

                    questions = (
                        _safe_generate_interview_questions(
                            resume_text=entry["resume_text"],
                            jd_text=final_jd_text,
                            matched_skills=matched,
                            missing_skills=missing,
                            job_title=result.get("job_title", "Target Role"),
                        )
                        if current_user.role == "recruiter"
                        else {"basic": [], "intermediate": [], "advanced": []}
                    )

                    scan_record = build_scan_record_from_result(
                        result=result,
                        user_id=current_user.id,
                        resume_path=entry["resume_path"],
                        final_jd_text=final_jd_text,
                        pass_threshold=pass_threshold,
                        interview_questions=questions,
                    )
                    db.add(scan_record)
                    staged_records.append((scan_record, entry["filename"]))
                except Exception as exc:
                    cleanup_resume_file_if_unused(entry["resume_path"], db)
                    errors.append({"filename": entry["filename"], "error": str(exc)})

        if staged_records:
            db.commit()
            for scan_record, filename in staged_records:
                db.refresh(scan_record)
                item = serialize_scan_response(
                    scan_record,
                    pass_threshold,
                    filename=filename,
                    role=current_user.role or "recruiter",
                )
                grouped[item["tier"]].append(item)

        for bucket in grouped.values():
            bucket.sort(key=lambda candidate: candidate["match_score"], reverse=True)

        return {
            "pass_threshold": pass_threshold,
            "medium_floor": max(0, pass_threshold - 20),
            "counts": {
                "strong": len(grouped["Strong"]),
                "medium": len(grouped["Medium"]),
                "weak": len(grouped["Weak"]),
                "errors": len(errors),
            },
            "strong": grouped["Strong"],
            "medium": grouped["Medium"],
            "weak": grouped["Weak"],
            "errors": errors,
        }
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"Bulk screening failed: {str(exc)}",
        ) from exc
    finally:
        if jd_temp_path and os.path.exists(jd_temp_path):
            try:
                os.remove(jd_temp_path)
            except OSError:
                pass


# ============================================================
# HISTORY & DELETE ROUTES
# ============================================================

@app.get("/history")
def get_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(ResumeScan)
    if current_user.role != "recruiter":
        query = query.filter(ResumeScan.user_id == current_user.id)

    scans = query.order_by(ResumeScan.created_at.desc()).all()
    payload = []

    for scan in scans:
        questions = (
            ensure_scan_has_questions(scan, db, persist=False)
            if current_user.role == "recruiter"
            else {"basic": [], "intermediate": [], "advanced": []}
        )
        payload.append(
            serialize_scan_response(
                scan,
                pass_threshold=scan.threshold_used,
                questions_override=questions,
                role=current_user.role or "recruiter",
            )
        )

    return payload


@app.delete("/history/{scan_id}")
def delete_history_item(
    scan_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scan = db.query(ResumeScan).filter(ResumeScan.id == scan_id).first()
    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found")

    if current_user.role != "recruiter" and scan.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to delete this scan")

    file_path = scan.resume_file_path
    db.delete(scan)
    db.commit()
    cleanup_resume_file_if_unused(file_path, db)
    return {"deleted": True, "id": scan_id}


@app.delete("/history")
def clear_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(ResumeScan)
    if current_user.role != "recruiter":
        query = query.filter(ResumeScan.user_id == current_user.id)

    paths = [row[0] for row in query.with_entities(ResumeScan.resume_file_path).all() if row[0]]
    deleted_count = query.delete(synchronize_session=False)
    db.commit()
    for path in set(paths):
        cleanup_resume_file_if_unused(path, db)
    return {"deleted_count": deleted_count}