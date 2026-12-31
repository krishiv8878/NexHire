import os
import tempfile

os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "test.db")

from fastapi.testclient import TestClient  # noqa: E402

from app import database  # noqa: E402
from app.main import app  # noqa: E402

H = {"X-Requested-With": "krishiv"}
JD = "Data Analyst\nRequired: SQL, Excel, Python and Power BI skills. Good communication and statistics knowledge for weekly reporting."
CV = "Asha Example\nExperience\nAnalyst, Alpha | Jan 2022 - Dec 2023\n- Built dashboards in Excel and SQL for 4 managers\nSkills\nPython, SQL, Excel, communication"


def person(email):
    client = TestClient(app)
    res = client.post("/api/auth/signup", headers=H,
                      json={"name": "Test User", "email": email, "password": "password123"})
    assert res.status_code == 200
    return client


def test_flow():
    a, b = person("a@example.com"), person("b@example.com")
    body = {"resume": CV, "jd": JD, "file": "cv.txt"}
    first = a.post("/api/screen", headers=H, json=body).json()
    again = a.post("/api/screen", headers=H, json=body).json()
    assert first["r"]["kw"] == again["r"]["kw"] and first["exp"] == "2 years"
    assert len(a.get("/api/scans").json()) == 1
    # another candidate cannot see or delete it
    assert b.get("/api/scans").json() == []
    assert b.delete(f"/api/scans/{again['scan_id']}", headers=H).status_code == 404
    # an approved recruiter can see it
    with database.connect() as db:
        db.execute("UPDATE users SET is_recruiter = 1 WHERE email = 'b@example.com'")
    assert len(b.get("/api/scans").json()) == 1
    # not logged in, and missing header
    assert TestClient(app).get("/api/scans").status_code == 401
    assert a.post("/api/screen", json=body).status_code == 403
    up = a.post("/api/extract", headers=H, files={"file": ("cv.txt", CV.encode())})
    assert "Asha" in up.json()["text"]


def test_job_title():
    from app.jobtitle import find_job_title
    assert find_job_title("Krishiv Innovations is looking for a Azure Databricks Infrastructure Engineer to join.") \
        == "Azure Databricks Infrastructure Engineer"
    assert find_job_title("Job Title: Senior .NET Developer (Remote)") == "Senior .NET Developer"
    assert find_job_title("About the company and our work.", "Full Stack Developer_261120_133609 1.pdf") \
        == "Full Stack Developer"
    assert find_job_title("Azure Solution Architect (Remote) 8+ Years") == "Azure Solution Architect"


def test_roles():
    c = TestClient(app)
    who = {"email": "r@example.com", "password": "password123"}
    assert c.post("/api/auth/signup", headers=H, json={**who, "name": "R", "role": "recruiter"}).status_code == 200
    wrong = c.post("/api/auth/login", headers=H, json={**who, "role": "candidate"})
    assert wrong.status_code == 403 and 'registered as "recruiter"' in wrong.json()["detail"]
    assert c.post("/api/auth/login", headers=H, json={**who, "role": "recruiter"}).status_code == 200
    # choosing recruiter alone does not open other people's scans
    assert c.get("/api/auth/me").json()["recruiter"] is False
    again = c.post("/api/auth/signup", headers=H, json={**who, "name": "R"})
    assert again.status_code == 409 and again.json()["detail"] == "Email is already registered"


def test_synonyms_and_evidence():
    from app import engine
    r = engine.analyze("Sam Lee\nExperience\n- Tuned Postgres queries for the billing team\n- Built ADF pipelines for 20 tables",
                       "Data Engineer\nRequired: PostgreSQL and Azure Data Factory.")
    assert r["kw"] == 100 and r["missing"] == []
    assert {k["found"] for k in r["matched"]} == {"postgres", "adf"}
    assert any("ADF pipelines" in k["line"] for k in r["matched"])


def test_saved_jds_and_shortlist(monkeypatch):
    from app import config, mailer
    a, b = person("jd-a@example.com"), person("jd-b@example.com")
    saved = a.post("/api/jds", headers=H, json={"text": JD}).json()
    assert saved["new"] and not a.post("/api/jds", headers=H, json={"text": JD}).json()["new"]
    assert b.get("/api/jds").json() == []
    assert b.delete(f"/api/jds/{saved['id']}", headers=H).status_code == 404

    scan = a.post("/api/screen", headers=H, json={"resume": CV + "\nasha@example.com", "jd": JD}).json()
    mail = {"recipients": [{"scan_id": scan["scan_id"], "email": "asha@example.com"}],
            "subject": "Shortlisted for {role}", "message": "Dear {name}, you are shortlisted."}
    assert a.post("/api/shortlist", headers=H, json=mail).status_code == 403
    with database.connect() as db:
        db.execute("UPDATE users SET is_recruiter = 1 WHERE email = 'jd-a@example.com'")
    sent = []
    monkeypatch.setattr(config, "SMTP_HOST", "smtp.test")
    monkeypatch.setattr(mailer, "send_mail", lambda to, subject, body, reply_to="": sent.append((to, subject, body)))
    assert a.post("/api/shortlist", headers=H, json=mail).json()["failed"] == []
    assert sent[0][0] == "asha@example.com" and "Asha Example" in sent[0][2]
    row = [s for s in a.get("/api/scans").json() if s["id"] == scan["scan_id"]][0]
    assert row["emailed"] and row["email"] == "asha@example.com"
