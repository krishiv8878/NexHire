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
