"""Saved job descriptions and shortlist emails."""
import time

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from . import config, database, engine, mailer
from .auth import EMAIL, current_user, limit
from .jobtitle import find_job_title

router = APIRouter(prefix="/api")


class SaveJD(BaseModel):
    text: str = Field(min_length=100, max_length=30000)
    file: str = Field(default="", max_length=200)


@router.get("/jds")
def list_jds(user=Depends(current_user)):
    with database.connect() as db:
        rows = db.execute("SELECT id, title, text FROM jds WHERE user_id = ? ORDER BY created DESC, id DESC",
                          (user["id"],)).fetchall()
    return [dict(r) for r in rows]


@router.post("/jds")
def save_jd(data: SaveJD, user=Depends(current_user)):
    text = engine.clean(data.text)
    title = find_job_title(text, data.file) or text.split("\n")[0][:60]
    with database.connect() as db:
        old = db.execute("SELECT id, title FROM jds WHERE user_id = ? AND text = ?", (user["id"], text)).fetchone()
        if old:
            return {"id": old["id"], "title": old["title"], "new": False}
        if db.execute("SELECT COUNT(*) FROM jds WHERE user_id = ?", (user["id"],)).fetchone()[0] >= 100:
            raise HTTPException(400, "You have 100 saved job descriptions. Delete one first.")
        new_id = db.execute("INSERT INTO jds (user_id, title, text, created) VALUES (?,?,?,?)",
                            (user["id"], title[:120], text, int(time.time()))).lastrowid
    return {"id": new_id, "title": title[:120], "new": True}


@router.delete("/jds/{jd_id}")
def delete_jd(jd_id: int, user=Depends(current_user)):
    with database.connect() as db:
        if not db.execute("DELETE FROM jds WHERE id = ? AND user_id = ?", (jd_id, user["id"])).rowcount:
            raise HTTPException(404, "Job description not found.")
    return {"ok": True}


class Recipient(BaseModel):
    scan_id: int
    email: str = Field(pattern=EMAIL, max_length=200)


class Shortlist(BaseModel):
    recipients: list[Recipient] = Field(min_length=1, max_length=25)
    subject: str = Field(min_length=1, max_length=200)
    message: str = Field(min_length=10, max_length=5000)


@router.post("/shortlist")
def shortlist(data: Shortlist, request: Request, user=Depends(current_user)):
    """Sends only when an approved recruiter has reviewed the text and pressed Send."""
    if not user["is_recruiter"]:
        raise HTTPException(403, "Only approved recruiters can send emails.")
    if not config.SMTP_HOST:
        raise HTTPException(400, "Email is not set up. Add the SMTP settings in .env and restart.")
    limit(request, "shortlist", most=10)
    sent, failed = [], []
    for person in data.recipients:
        with database.connect() as db:
            scan = db.execute("SELECT name, role FROM scans WHERE id = ?", (person.scan_id,)).fetchone()
        if not scan:
            failed.append(person.email)
            continue

        def fill(text):
            return text.replace("{name}", scan["name"]).replace("{role}", scan["role"] or "the role")

        try:
            mailer.send_mail(person.email, fill(data.subject), fill(data.message), reply_to=user["email"])
        except Exception as error:
            print(f"[shortlist email failed] {person.email}: {type(error).__name__}")
            failed.append(person.email)
            continue
        sent.append(person.scan_id)
        with database.connect() as db:
            db.execute("UPDATE scans SET emailed = ?, email = ? WHERE id = ?",
                       (int(time.time()), person.email, person.scan_id))
    return {"sent": sent, "failed": failed}
