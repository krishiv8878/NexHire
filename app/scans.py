import re
import time
from datetime import datetime

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

from . import database, engine
from .auth import current_user
from .extract import MAX_BYTES, extract_text
from .jobtitle import find_job_title

router = APIRouter(prefix="/api")


class Analyze(BaseModel):
    resume: str = Field(max_length=60000)
    jd: str = Field(max_length=30000)
    title: str = Field(default="", max_length=200)


class Screen(Analyze):
    file: str = Field(default="Pasted text", max_length=200)
    jd_file: str = Field(default="", max_length=200)
    threshold: int = Field(default=61, ge=1, le=100)


@router.post("/extract")
def extract(file: UploadFile = File(...), user=Depends(current_user)):
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "Each file must be 5 MB or smaller.")
    try:
        text = extract_text(file.filename or "", data)
    except Exception:
        raise HTTPException(400, "That file could not be read. Use PDF, DOCX or TXT.")
    if not text.strip():
        raise HTTPException(400, "No text found. The file may be a scanned image.")
    return {"text": text[:60000]}


@router.post("/analyze")
def analyze(data: Analyze, user=Depends(current_user)):
    return engine.analyze(data.resume, data.jd, data.title)


@router.post("/screen")
def screen(data: Screen, user=Depends(current_user)):
    """Score one resume against one job and save it. Scores are always computed here."""
    role = data.title.strip() or find_job_title(engine.clean(data.jd), data.jd_file)
    r = engine.analyze(data.resume, data.jd, role)
    if not r["matched"] and not r["missing"]:
        raise HTTPException(400, "No keywords found in the job description.")
    work = engine.work_history(r["text"])
    name = engine.candidate_name(r["text"], data.file)
    exp = engine.experience_label(work)
    found = re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", r["text"])
    email = found.group() if found else ""
    with database.connect() as db:
        old = db.execute("SELECT emailed FROM scans WHERE user_id=? AND report_id=? AND file=?",
                         (user["id"], r["id"], data.file)).fetchone()
        db.execute("DELETE FROM scans WHERE user_id=? AND report_id=? AND file=?",
                   (user["id"], r["id"], data.file))
        scan_id = db.execute(
            "INSERT INTO scans (user_id, report_id, name, role, experience, score, threshold,"
            " matched, missing, file, created, email, emailed) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (user["id"], r["id"], name, role, exp, r["kw"], data.threshold,
             ", ".join(k["name"] for k in r["matched"]),
             ", ".join(k["name"] for k in r["missing"]),
             data.file, int(time.time()), email, old["emailed"] if old else 0)).lastrowid
    return {"r": r, "scan_id": scan_id, "name": name, "role": role, "exp": exp, "work": work}


def record(row) -> dict:
    passed = row["score"] >= row["threshold"]
    medium = row["score"] >= row["threshold"] - 20
    return {"id": row["id"], "name": row["name"], "role": row["role"], "exp": row["experience"],
            "score": row["score"], "level": "High" if passed else "Mid" if medium else "Low",
            "status": "PASS" if passed else "REJECT", "matched": row["matched"],
            "missing": row["missing"], "file": row["file"],
            "date": datetime.fromtimestamp(row["created"]).strftime("%d/%m/%Y"),
            "day": datetime.fromtimestamp(row["created"]).strftime("%Y-%m-%d"),
            "email": row["email"], "emailed": bool(row["emailed"])}


def scope(user):
    """Recruiters may touch every scan, candidates only their own."""
    return ("1=1", ()) if user["is_recruiter"] else ("user_id = ?", (user["id"],))


@router.get("/scans")
def list_scans(mine: bool = False, user=Depends(current_user)):
    where, args = ("user_id = ?", (user["id"],)) if mine else scope(user)
    with database.connect() as db:
        rows = db.execute(f"SELECT * FROM scans WHERE {where} ORDER BY created DESC, id DESC LIMIT 500",
                          args).fetchall()
    return [record(r) for r in rows]


@router.delete("/scans/{scan_id}")
def delete_scan(scan_id: int, user=Depends(current_user)):
    where, args = scope(user)
    with database.connect() as db:
        if not db.execute(f"DELETE FROM scans WHERE id = ? AND {where}", (scan_id, *args)).rowcount:
            raise HTTPException(404, "Scan not found.")
    return {"ok": True}
