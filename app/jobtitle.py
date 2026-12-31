"""Finds just the job title, e.g. 'Azure Databricks Infrastructure Engineer'."""
import re

NOUN = (r"(?:Engineer|Developer|Architect|Analyst|Manager|Consultant|Administrator|Designer|Specialist|"
        r"Scientist|Executive|Officer|Lead|Intern|Tester|Recruiter|Accountant|Associate|Coordinator|Director)")
# up to six Capitalised words (or .NET, C#) ending with a role noun
TITLE = re.compile(r"((?:(?:[A-Z][A-Za-z0-9+#./&-]*|\.NET)[ \t]+){0,6}" + NOUN + r")\b")
LEAD = re.compile(r"^(?:(?:We|Our|The|A|An|Hiring|Urgent|Immediate|Opening|For|Job|Title|Role|Position|"
                  r"Looking|Seeking|Required|Wanted|Description|JD)\b[\s:\-]*)+", re.I)


def _tidy(title: str) -> str:
    title = LEAD.sub("", title).strip(" -:|,.")
    return title if 3 <= len(title) <= 70 else ""


def _first(text: str) -> str:
    for match in TITLE.finditer(text):
        found = _tidy(match.group(1))
        if found:
            return found
    return ""


def _from_filename(filename: str) -> str:
    name = re.sub(r"\.[^.]+$", "", filename or "")
    name = re.sub(r"[_\-]+", " ", name)
    name = re.sub(r"\(\d+\)|\b\d+\b|\b(?:JD|job description)\b", " ", name, flags=re.I)
    return re.sub(r"\s+", " ", name).strip()


def find_job_title(jd: str, filename: str = "") -> str:
    lines = [l.strip() for l in jd.split("\n") if l.strip()]
    # 1. "Job Title: X"
    for line in lines[:25]:
        m = re.match(r"(?i)^\W*(?:job title|job role|position|role|designation|title)\s*[:\-–]\s*(.+)$", line)
        if m:
            found = _first(m.group(1)) or _tidy(re.split(r"[(|,]", m.group(1))[0])
            if found:
                return found
    text = " ".join(lines[:40])
    # 2. "looking for a X", "hiring an X"
    for m in re.finditer(r"(?i)\b(?:looking for|hiring|seeking|need(?:s|ed)?)\s+(?:an?\s+|the\s+)?(.{3,100})", text):
        found = _first(m.group(1))
        if found:
            return found
    # 3. the file name, when it names a role
    name = _from_filename(filename)
    if re.search(r"(?i)\b" + NOUN + r"\b", name):
        return name
    # 4. any title near the top, else the first line
    return _first("\n".join(lines[:15])) or name or (lines[0][:60] if lines else "Not specified")
