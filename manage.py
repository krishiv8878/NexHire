"""Admin commands:
    python manage.py users
    python manage.py make-recruiter someone@company.com
    python manage.py remove-recruiter someone@company.com
"""
import sys

from app import database

database.init()
command = sys.argv[1] if len(sys.argv) > 1 else ""

with database.connect() as db:
    if command == "users":
        for u in db.execute("SELECT name, email, is_recruiter FROM users"):
            print(u["email"], "|", u["name"], "|", "recruiter" if u["is_recruiter"] else "candidate")
    elif command in ("make-recruiter", "remove-recruiter") and len(sys.argv) == 3:
        recruiter = command == "make-recruiter"
        done = db.execute("UPDATE users SET is_recruiter = ?, role = ? WHERE email = ?",
                          (recruiter, "recruiter" if recruiter else "candidate", sys.argv[2].lower())).rowcount
        print("Done." if done else "No user with that email.")
    else:
        print(__doc__)
