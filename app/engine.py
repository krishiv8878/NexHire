"""Scoring engine. The same resume and job description always give the same score."""
import math
import re
import unicodedata
from datetime import date

ENGINE_VERSION = "1.4"

SKILLS = [s.split("|") for s in (
    'javascript|js|ecmascript,typescript,python,java,c++,c#,golang,php,ruby,swift,kotlin,html|html5,'
    'css|css3,react|reactjs|react.js,angular,vue|vue.js,node.js|nodejs|node,'
    'express.js|expressjs,django,flask,spring boot,.net|dotnet|asp.net,laravel,sql,mysql,'
    'postgresql|postgres|postgre sql,mongodb|mongo db|mongo,redis,oracle,nosql,aws|amazon web services,azure,'
    'gcp|google cloud|google cloud platform,docker,kubernetes|k8s,jenkins,git,github,ci/cd|cicd|ci-cd|continuous integration|continuous delivery|continuous deployment,linux,terraform,'
    'rest api|rest apis|restful|restful api|restful apis|rest services,graphql,microservices,machine learning|ml,deep learning,'
    'artificial intelligence|ai,data analysis|data analytics,data science,data visualization,'
    'statistics,pandas,numpy,tensorflow,pytorch,nlp|natural language processing,power bi|powerbi,tableau,excel,spark|apache spark|pyspark,hadoop,'
    'etl,agile,scrum,jira,project management,product management,stakeholder management,testing,'
    'unit testing,selenium,automation,debugging,cybersecurity,networking,cloud computing,devops,'
    'system design,data structures,algorithms,oop|object oriented|object-oriented|object oriented programming,figma,adobe xd,photoshop,'
    'illustrator,ui design,ux design,user research,wireframing,prototyping,seo,sem,'
    'google analytics,google ads,content marketing,digital marketing,social media,'
    'email marketing,copywriting,branding,market research,crm,salesforce,hubspot,'
    'lead generation,sales,business development,negotiation,account management,customer service,'
    'accounting,tally,gst,taxation,auditing,financial analysis,financial modeling,budgeting,'
    'forecasting,bookkeeping,payroll,reconciliation,sap,erp,recruitment,talent acquisition,'
    'onboarding,employee engagement,performance management,hr policies,supply chain,logistics,'
    'procurement,inventory management,quality control,six sigma,lean,autocad,solidworks,'
    'operations,aks|azure kubernetes service,app service|app services,front door,'
    'application gateway|app gateway,waf|web application firewall|waf v2,apache kafka|kafka,'
    'blob storage,azure functions|function apps,api management|apim,'
    'application insights|app insights,azure monitor,log analytics,key vault,'
    'entra id|azure ad|azure active directory,'
    'rbac|role based access control|role-based access control,'
    'virtual network|virtual networks|vnet|vnets,'
    'nsg|network security group|network security groups,private endpoint|private endpoints,'
    'load balancer|load balancing,traffic manager,azure sql,cosmos db|cosmosdb,service bus,'
    'event hub|event hubs,event grid,azure devops,bicep,arm templates|arm template,helm,'
    'prometheus,grafana,disaster recovery,high availability,backup|backups,monitoring,'
    'incident management,change management,capacity planning,'
    'cost optimization|cost optimisation,operational support,troubleshooting,architecture,'
    'configuration,procedures,documentation,runbook|runbooks,sla|slas,itil,root cause analysis,'
    'patching,identity and access management|iam,encryption,firewall|firewalls,dns,ssl|tls,vpn,'
    'expressroute,defender for cloud,microsoft sentinel,security,containers|container,sonarqube,'
    'appsec|application security,network security,azure defender|microsoft defender,'
    'azure data factory|adf,azure data lake|adls|adls gen2|azure data lake storage|data lake,'
    'databricks|azure databricks,azure synapse|synapse|synapse analytics,delta lake,unity catalog,snowflake,'
    'airflow|apache airflow,sql server|mssql|ms sql,ssis|sql server integration services,ssrs,'
    'infrastructure as code|iac,virtual machines|virtual machine|azure vm|azure vms,elasticsearch|elastic search,'
    'communication,leadership,teamwork,problem solving|problem-solving,time management,'
    'critical thinking,collaboration,presentation,mentoring'
).split(",")]

STOP = set((
    'a an and are as at be been being but by can could do does for from had has have he her his '
    'how i if in into is it its may more most must no not of on or our should so such than that '
    'the their them then there these they this those through to too under up us was we were '
    'what when where which while who will with within would you your yours about above across '
    'after all also am any among because before between both during each few further here just '
    'like make many much new now off once only other out over own same some very via well '
    'ability able apply applicant applicants background based benefits candidate candidates '
    'career company day degree description desired duties ensure environment equivalent etc '
    'excellent experience experienced familiarity field good great help hiring including job '
    'join knowledge looking minimum need needed needs opportunity plus position preferred '
    'qualification qualifications related required requirement requirements responsibilities '
    'responsibility role roles salary skill skills strong team teams time understanding use '
    'used using various want work working years year best build building drive provide support '
    'perform manage maintain develop developing create creating proven hands own'
).split())

VERBS = set((
    'achieved administered analyzed analysed architected automated boosted built closed '
    'collaborated completed conducted coordinated created cut decreased delivered deployed '
    'designed developed directed drove eliminated engineered established executed expanded '
    'generated grew headed implemented improved increased initiated integrated introduced '
    'launched led maintained managed mentored migrated negotiated optimized optimised organized '
    'organised oversaw planned prepared produced reduced redesigned resolved saved scaled '
    'secured spearheaded streamlined supervised tested trained transformed upgraded won wrote '
    'achieve administer analyze architect automate build collaborate conduct configure '
    'configured coordinate create define defined deliver deploy design develop drive enable '
    'enabled ensure ensured establish execute implement improve integrate lead maintain manage '
    'mentor migrate monitor monitored optimize oversee perform performed plan prepare provide '
    'provided reduce resolve review reviewed secure support supported test troubleshoot '
    'troubleshot upgrade validate validated'
).split())

A = re.ASCII
BULLET = re.compile(r"^\s*([•●▪■◦‣∙·○*\-➢➤✓✔❖\uf0b7\uf0a7\uf0d8\uf0fc>]|\d+[.)])\s+")
HEADINGS = {
    "summary": r"^(professional |career )?(summary|profile|objective|about me)\b",
    "experience": r"^(work |professional |relevant )?(experience|employment|work history|internships?)\b",
    "education": r"^(education|academic)",
    "skills": r"^(technical |key |core )?(skills|competencies)\b",
    "projects": r"^(academic |personal |key )?projects\b",
    "other": r"^(certifications?|achievements|awards|languages|interests|hobbies|declaration)\b",
}


def clean(text: str) -> str:
    t = unicodedata.normalize("NFKC", text or "").replace("\r\n", "\n").replace("\r", "\n")
    for old, new in (("\u2018", "'"), ("\u2019", "'"), ("\u201c", '"'), ("\u201d", '"'),
                     ("\u2013", "-"), ("\u2014", "-"), ("\u00ad", "")):
        t = t.replace(old, new)
    t = re.sub(r"[ \t\u00a0]+", " ", t)
    return re.sub(r" ?\n ?", "\n", t).strip()


def js_round(x: float) -> int:
    return math.floor(x + 0.5)


def count(text: str, forms: list[str]) -> int:
    extra = r"(?! (at|in)\b)" if forms[0] == "excel" else ""
    return sum(len(list(re.finditer(rf"(^|[^a-z0-9+#]){re.escape(f)}(?![a-z0-9+#]){extra}", text, A)))
               for f in forms)


def stem(word: str) -> str:
    if len(word) <= 4:
        return word
    return re.sub(r"e$", "", re.sub(r"(ing|ed|es|s)$", "", word))


def words(text: str) -> list[str]:
    return re.findall(r"[a-z][a-z0-9+#]*", text)


def keywords(jd: str) -> list[dict]:
    out, used = [], set()
    # "Azure Data Factory" is one skill, so it does not also ask for "Azure" by itself
    azure_products = [f for forms in SKILLS for f in forms if f.startswith("azure ")]
    for forms in SKILLS:
        text = jd
        if forms[0] == "azure":
            for product in azure_products:
                text = text.replace(product, " ")
        n = count(text, forms)
        if n:
            out.append({"name": forms[0], "forms": forms, "count": n,
                        "weight": 4 if n > 1 else 3, "skill": True})
            used.update(stem(w) for f in forms for w in words(f))
    if len(out) >= 8:
        return out
    freq, first = {}, {}
    for w in words(jd):
        if len(w) < 3 or w in STOP:
            continue
        s = stem(w)
        if s in used:
            continue
        freq[s] = freq.get(s, 0) + 1
        first.setdefault(s, w)
    for s, n in sorted((i for i in freq.items() if i[1] > 1), key=lambda i: (-i[1], i[0]))[:10]:
        out.append({"name": first[s], "stem": s, "count": n, "weight": 1, "skill": False})
    return out


def heading_of(line: str) -> str:
    low = BULLET.sub("", line.lower()).strip()
    if len(low.split(" ")) <= 5:
        for key, pattern in HEADINGS.items():
            if re.search(pattern, low, A):
                return key
    return ""


def parse_lines(text: str):
    found, section, lines = set(), "", []
    for raw in text.split("\n"):
        if not raw.strip():
            continue
        head = heading_of(raw)
        if head:
            section = head
            found.add(head)
            continue
        bullet = bool(BULLET.search(raw))
        prev = lines[-1] if lines else None
        if (not bullet and prev and prev["section"] == section
                and not re.search(r"[.!?:]$", prev["text"])
                and (re.search(r"^[a-z(]", raw)
                     or re.search(r"(,|&| and| with| to| of| for| the| in)$", prev["text"]))):
            prev["text"] += " " + raw
            continue
        lines.append({"text": BULLET.sub("", raw).strip(), "bullet": bullet, "section": section})
    return found, lines


def has_number(line: str) -> bool:
    t = re.sub(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.? ?'?\d{2,4}\b",
               " ", line.lower(), flags=A)
    t = re.sub(r"\b(19|20)\d{2}\b", " ", t, flags=A)
    return bool(re.search(r"(^|[^a-z0-9])[$₹€£]?\d[\d,.]*(%|\+|k\b|m\b|x\b)?(?![a-z0-9])", t, A))


def fnv(text: str) -> str:
    h = 2166136261
    data = text.encode("utf-16-le", errors="surrogatepass")
    for i in range(0, len(data), 2):
        h = ((h ^ (data[i] | data[i + 1] << 8)) * 16777619) & 0xFFFFFFFF
    return f"{h:08X}"


def add_evidence(matched: list[dict], lines: list[dict]):
    """Note the resume line that proves each matched keyword, and the wording found there."""
    order = {"experience": 0, "projects": 0, "summary": 1}
    ranked = sorted(lines, key=lambda l: (order.get(l["section"], 2), len(l["text"].split()) < 6))
    for k in matched:
        k["line"], k["found"] = "", ""
        for l in ranked:
            low = l["text"].lower()
            if k["skill"]:
                hit = next((f for f in sorted(k["forms"], key=len, reverse=True) if count(low, [f])), "")
            else:
                hit = next((w for w in words(low) if stem(w) == k["stem"]), "")
            if hit:
                k["line"], k["found"] = l["text"][:300], hit
                break


def analyze(resume_raw: str, jd_raw: str, title_raw: str = "") -> dict:
    resume, jd_text, title = clean(resume_raw), clean(jd_raw), clean(title_raw).lower()
    low, jd = resume.lower(), jd_text.lower()
    flat, jd_flat = low.replace("\n", " "), jd.replace("\n", " ")
    found, lines = parse_lines(resume)
    stems = {stem(w) for w in words(flat)}

    keys = keywords(jd_flat)
    matched, missing, total, got = [], [], 0, 0
    for k in keys:
        ok = count(flat, k["forms"]) > 0 if k["skill"] else k["stem"] in stems
        total += k["weight"]
        if ok:
            got += k["weight"]
            matched.append(k)
        else:
            missing.append(k)
    add_evidence(matched, lines)
    missing.sort(key=lambda k: (-k["weight"], k["name"]))

    if not title:
        first = re.sub(r"^(job title|position|role)\s*[:\-]\s*", "", jd.split("\n")[0]).strip()
        if first and len(first.split(" ")) <= 7 and not re.search(r"[.:]$", first):
            title = first
    title = re.sub(r"\([^)]*\)", " ", title)
    title = re.sub(r"\b\d+\s*\+?\s*(-\s*\d+\s*)?(years?|yrs?)\b.*$", "", title, flags=A)
    title = re.sub(r"\s+", " ", re.split(r"[|,]| - ", title)[0]).strip()
    title_words = [w for w in words(title) if w not in STOP]

    body = [l for l in lines if l["section"] in ("experience", "projects") and len(l["text"].split(" ")) >= 6]
    if not body:
        body = [l for l in lines if len(l["text"].split(" ")) >= 6
                and (l["bullet"] or not l["section"]) and "@" not in l["text"]]
    numbered = [l for l in body if has_number(l["text"])]
    verbs = {w[0] for w in (words(l["text"].lower()) for l in lines) if w and w[0] in VERBS}

    checks = [{"name": "Keyword match", "max": 100, "pts": 100 * got / total if total else 0,
               "note": f"{len(matched)} of {len(keys)} job keywords found"}]
    if title_words:
        hit = sum(1 for w in title_words if stem(w) in stems)
        checks.append({"name": "Job title match", "max": 10, "pts": 10 * hit / len(title_words),
                       "note": f"{hit} of {len(title_words)} title words found in your resume"})
    checks.append({"name": "Measurable results", "max": 15,
                   "pts": 15 * min(1, (len(numbered) / len(body)) / 0.5) if body else 0,
                   "note": f"{len(numbered)} of {len(body)} experience lines contain a number"})
    checks.append({"name": "Action verbs", "max": 10, "pts": min(10, len(verbs) * 1.25),
                   "note": f"{len(verbs)} different action verbs start your lines (8 gives full marks)"})
    lost = [n for n in ("summary", "experience", "education", "skills")
            if n not in found and not (n == "experience" and "projects" in found)]
    checks.append({"name": "Resume sections", "max": 10, "pts": 10 * (4 - len(lost)) / 4,
                   "note": "Heading not found: " + ", ".join(lost) if lost else "All main headings found"})

    wc = len(flat.split())
    email = bool(re.search(r"[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}", low))
    phone = bool(re.search(r"(\+?\d[\d ()-]{8,}\d)", low, A))
    linked, length_ok = "linkedin" in low, 300 <= wc <= 900
    checks.append({"name": "Contact details and length", "max": 5,
                   "pts": 1.5 * email + 1.5 * phone + 1.0 * linked + 1.0 * length_ok,
                   "note": f"{wc} words"})

    rest = checks[1:]
    score = js_round(100 * sum(c["pts"] for c in rest) / sum(c["max"] for c in rest))
    kw = js_round(100 * got / total) if total else 0

    fixes = []
    top = [k["name"] for k in missing if k["skill"]][:6]
    if top:
        fixes.append("Add these job skills where they are true for you: " + ", ".join(top) + ".")
    if title_words and checks[1]["pts"] < checks[1]["max"]:
        fixes.append(f'Use the job title "{title}" in your summary or headline if it describes you.')
    if body and len(numbered) / len(body) < 0.5:
        fixes.append("Add real figures (percentage, amount, count or time saved) to at least half of your experience lines.")
    if not body:
        fixes.append("Add experience or project lines that describe what you did and the result.")
    if len(verbs) < 8:
        fixes.append("Start more lines with action verbs such as built, led, reduced or delivered.")
    if lost:
        fixes.append("Add clear headings for: " + ", ".join(lost) + ".")
    if not email:
        fixes.append("Add your email address.")
    if not phone:
        fixes.append("Add your phone number.")
    if not linked:
        fixes.append("Add your LinkedIn profile link.")
    if not length_ok:
        fixes.append("Your resume is short. Aim for 300 to 900 words." if wc < 300
                     else "Your resume is long. Trim it to under 900 words.")

    return {"kw": kw, "score": score, "checks": checks, "matched": matched, "missing": missing,
            "fixes": fixes, "weak": [l["text"] for l in body if not has_number(l["text"])][:6],
            "text": resume,
            "id": fnv("\u0001".join([ENGINE_VERSION, resume, jd_text, clean(title_raw).lower()]))}


def candidate_name(text: str, filename: str) -> str:
    for line in text.split("\n")[:6]:
        l = re.split(r"[|,]| - ", line)[0].strip()
        if (re.search(r"^[A-Za-z][A-Za-z.' ]{2,40}$", l) and 2 <= len(l.split(" ")) <= 4
                and not re.search(r"\b(skills|summary|profile|resume|curriculum|experience|objective|education|"
                                  r"engineer|architect|developer|analyst|manager|consultant)\b", l, re.I)):
            return l
    if filename and filename != "Pasted text":
        return re.sub(r"[_-]+", " ", re.sub(r"\.[^.]+$", "", filename))
    return "Unnamed candidate"


MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
DATE = r"((?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?[ ,'-]*|(?:0?[1-9]|1[0-2])[/.])?(?:19|20)\d{2})"
RANGE = re.compile(DATE + r"\s*(?:-|to|till|until)\s*(?:" + DATE + r"|(present|current|now|till date|date))", re.I)


def month_no(value: str):
    year = int(re.search(r"(19|20)\d\d", value).group())
    word = re.search(r"[a-z]{3}", value.lower())
    num = re.search(r"^(\d{1,2})[/.]", value)
    month = MONTHS.index(word.group()) if word and word.group() in MONTHS else int(num.group(1)) - 1 if num else 0
    return year * 12 + month, bool(word or num)


def span(months: int) -> str:
    years, rest = divmod(months, 12)
    parts = []
    if years:
        parts.append(f"{years} year" + ("s" if years > 1 else ""))
    if rest:
        parts.append(f"{rest} month" + ("s" if rest > 1 else ""))
    return " ".join(parts) or "under a month"


def work_history(text: str, today: date | None = None) -> dict:
    today = today or date.today()
    now = today.year * 12 + today.month - 1
    section, jobs, prev = "", [], ""
    for line in text.split("\n"):
        if not BULLET.sub("", line.lower()).strip():
            continue
        head = heading_of(line)
        if head:
            section, prev = head, ""
            continue
        if section in ("education", "projects", "other"):
            continue
        for m in RANGE.finditer(line):
            start, start_exact = month_no(m.group(1))
            end, end_exact = (now, True) if m.group(3) else month_no(m.group(2))
            if start_exact and end_exact:
                end += 1
            if end <= start or start > now:
                continue
            name = line.replace(m.group(0), "")
            name = re.sub(r"[()|,\-:]+\s*$", "", name)
            name = re.sub(r"^[\s()|,\-:]+", "", name).replace("()", "").strip()
            jobs.append({"name": (name if len(name) > 3 else prev) or "Role", "from": start,
                         "to": min(end, now + 1), "period": m.group(0)})
        prev = line[:90]
    total, last = 0, -1
    for job in sorted(jobs, key=lambda j: j["from"]):
        begin = max(job["from"], last)
        if job["to"] > begin:
            total += job["to"] - begin
            last = job["to"]
    stated = max((float(x) for x in re.findall(r"(\d{1,2}(?:\.\d)?)\s*\+?\s*(?:years|yrs)", text, re.I)), default=0)
    return {"jobs": jobs, "total": total, "stated": stated}


def experience_label(work: dict) -> str:
    if work["total"]:
        return span(work["total"])
    return f"{work['stated']:g} years (stated)" if work["stated"] else "N/A"
