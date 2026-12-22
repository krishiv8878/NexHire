from __future__ import annotations

import hashlib
import json
import os
import re
import unicodedata
from pathlib import Path
from typing import Any, Callable, Dict, FrozenSet, List, Optional, Set, Tuple

RULESET_VERSION = "ats-deterministic-6.3.4"
DEFAULT_UNMAPPED_LOG = Path(__file__).resolve().parent.parent / "logs" / "unmapped_skills.jsonl"


# ============================================================
# RESUME / JD TEXT EXTRACTION (NO PAGE/TABLE TRUNCATION)
# ============================================================

def extract_text_from_file(file_path: str) -> str:
    """Extract text from PDF, DOCX, or TXT files including tables."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    suffix = path.suffix.lower()
    if suffix == ".txt":
        return path.read_text(encoding="utf-8", errors="ignore")

    if suffix == ".pdf":
        try:
            import pdfplumber

            parts: List[str] = []
            with pdfplumber.open(str(path)) as pdf:
                for page in pdf.pages:
                    text = page.extract_text() or ""
                    if text.strip():
                        parts.append(text)
                    for table in page.extract_tables() or []:
                        for row in table or []:
                            cells = [
                                re.sub(r"\s+", " ", (c or "")).strip()
                                for c in (row or [])
                                if c and str(c).strip()
                            ]
                            if cells:
                                parts.append(" | ".join(cells))
            return "\n".join(parts)
        except Exception:
            try:
                from pypdf import PdfReader

                reader = PdfReader(str(path))
                return "\n".join(page.extract_text() or "" for page in reader.pages)
            except Exception as exc:
                raise ValueError(f"Could not read PDF: {exc}") from exc

    if suffix == ".docx":
        try:
            from docx import Document

            doc = Document(str(path))
            parts: List[str] = [p.text for p in doc.paragraphs if p.text and p.text.strip()]
            for table in doc.tables:
                for row in table.rows:
                    cells = [
                        re.sub(r"\s+", " ", cell.text).strip()
                        for cell in row.cells
                        if cell.text and cell.text.strip()
                    ]
                    if cells:
                        parts.append(" | ".join(cells))
            return "\n".join(parts)
        except Exception as exc:
            raise ValueError(f"Could not read DOCX: {exc}") from exc

    raise ValueError("Unsupported file type. Use PDF, DOCX or TXT.")


def extract_candidate_name(text: str, filename: Optional[str] = None) -> str:
    """Extract candidate name from resume header lines, falling back to filename."""
    role_words = {
        "resume", "curriculum", "vitae", "architect", "engineer", "developer",
        "consultant", "manager", "lead", "analyst", "summary", "profile",
        "director", "specialist", "administrator", "integration", "cloud",
        "delivery", "technical", "senior", "junior", "principal", "staff",
    }
    if text:
        for raw_line in text.splitlines()[:10]:
            line = re.sub(r"\s+", " ", raw_line.strip(" \t\r\n|•-–—"))
            if not line or "@" in line or "http" in line.lower() or any(ch.isdigit() for ch in line):
                continue
            head = re.split(r"[|•–—]", line)[0].strip()
            head = re.sub(r"[®™©]+", "", head).strip()
            tokens = [t for t in head.split() if re.fullmatch(r"[A-Za-z.'-]{2,}", t)]
            if 1 <= len(tokens) <= 4:
                low_tokens = {t.lower().rstrip(".") for t in tokens}
                if low_tokens & role_words:
                    continue
                if len(tokens) == 1 and not (tokens[0].isupper() and len(tokens[0]) >= 3):
                    continue
                return " ".join(w.capitalize() for w in tokens)

    if filename:
        stem = os.path.splitext(os.path.basename(filename))[0]
        stem = re.sub(r"[_\-]+", " ", stem)
        stem = re.sub(
            r"\b(resume|cv|azure|aws|gcp|cloud|architect|engineer|developer|manager|sr|senior|jr|junior|lead|years|yrs)\b.*$",
            "",
            stem,
            flags=re.IGNORECASE,
        ).strip()
        words = [w for w in stem.split() if re.fullmatch(r"[A-Za-z'-]{2,}", w)]
        if 1 <= len(words) <= 3:
            return " ".join(w.capitalize() for w in words)

    return "Unknown Candidate"


def extract_job_title(jd_text: str, fallback: str = "Target Role") -> str:
    """Best-effort extraction of job title from JD text."""
    if not jd_text:
        return fallback
    bad_title_re = re.compile(
        r"\b(workstream|effort|what each developer does|deliverables|table|column)\b",
        re.I,
    )

    patterns = [
        r"(?im)^\s*(?:position|job\s*title|role|title)\s*[:\-]\s*(.+)$",
        r"(?im)^\s*(?:purpose|overview)\s*[:\-]\s*(.+)$",
    ]
    for pat in patterns:
        m = re.search(pat, jd_text)
        if m:
            candidate = re.sub(r"\s+", " ", m.group(1)).strip(" .|-")
            if 2 <= len(candidate) <= 80 and not bad_title_re.search(candidate):
                return candidate

    for line in jd_text.splitlines()[:8]:
        cleaned = re.sub(r"\s+", " ", line).strip(" .|-")
        if bad_title_re.search(cleaned):
            continue
        if re.search(
            r"\b(full\s*stack\s+developer|developer|engineer|architect|analyst|manager|lead|scientist)\b",
            cleaned,
            re.I,
        ):
            if len(cleaned) <= 80 and not cleaned.lower().startswith(("purpose", "scope", "about")):
                return cleaned

    role_match = re.search(
        r"\b((?:senior|lead|staff|principal|junior)?\s*(?:full[\s-]?stack|backend|frontend|cloud|data|software|platform)\s+(?:developer|engineer|architect))\b",
        jd_text[:800],
        flags=re.IGNORECASE,
    )
    if role_match:
        return re.sub(r"\s+", " ", role_match.group(1)).strip().title()
    return fallback


# ============================================================
# CANONICAL SKILL CATALOGUE (STRICT EQUIVALENCE, NO COLLISIONS)
# ============================================================

TYPO_FIXES: Tuple[Tuple[str, str], ...] = (
    ("c sharp", "c#"),
    ("c plus plus", "c++"),
    ("node js", "node.js"),
    ("react js", "react.js"),
    ("google cloud platfoms", "google cloud platform"),
    ("n-unity", "nunit"),
    ("$cl/cd$", "ci/cd"),
)

CHIP_EXCLUDED_SKILLS: FrozenSet[str] = frozenset({
    "event-driven integration",
})

SKILL_ALIASES: Dict[str, List[str]] = {
    "python": ["python3", "python 3", "python 3.x", "py"],
    "fastapi": ["fast api"],
    "django": ["django rest framework", "drf"],
    "flask": [],
    "java": ["core java", "jdk", "jvm"],
    "spring boot": ["springboot", "spring framework"],
    "javascript": ["js", "ecmascript", "es6", "es2015"],
    "typescript": ["ts"],
    "react": ["react.js", "reactjs", "react 16", "react 17", "react 18", "react 19"],
    "react native": ["react-native", "react native 0.79.5"],
    "redux": ["redux toolkit", "ngrx"],
    "next.js": ["nextjs"],
    "angular": ["angularjs", "angular4"],
    "vue.js": ["vue", "vuejs"],
    "node.js": ["nodejs", "express.js", "expressjs"],
    "c#": ["c sharp", "csharp", "c# 8.0"],
    ".net": ["dotnet", "dot net", ".net core", ".net framework", ".net 5", ".net 6", ".net 7", ".net 8", ".net 9", ".net 10"],
    "asp.net": ["asp.net core", "asp.net mvc", "web api"],
    "entity framework": ["ef", "ef core", "dapper"],
    "c++": ["cpp", "c plus plus"],
    "go": ["golang"],
    "rust": ["cargo"],
    "sql": ["ansi sql", "pl/sql", "t-sql"],
    "t-sql": ["tsql"],
    "pl/sql": ["plsql"],
    "microsoft sql server": ["sql server", "mssql", "ms sql server", "ms sql server 15", "sql server 2022", "azure sql"],
    "postgresql": ["postgres", "psql"],
    "mysql": ["mariadb", "my sql"],
    "mongodb": ["mongo"],
    "elasticsearch": ["opensearch"],
    "redis": ["valkey", "elasticache"],
    "snowflake": ["snowsql", "snowpark", "snowpipe", "snowpipe streaming", "dynamic tables"],
    "databricks": ["azure databricks", "databricks repos"],
    "databricks cli": ["databricks command line"],
    "databricks rest apis": ["databricks rest api", "databricks api"],
    "cluster policies": ["compute policies"],
    "secret scopes": ["databricks secrets"],
    "managed identities": ["managed identity"],
    "service principals": ["service principal"],
    "unity catalog": ["databricks unity catalog"],
    "delta lake": ["delta tables"],
    "bigquery": ["google bigquery"],
    "redshift": ["amazon redshift"],
    "fivetran": [],
    "dbt": ["dbt core", "dbt cloud", "data build tool"],
    "apache spark": ["spark", "pyspark"],
    "apache kafka": ["kafka", "confluent kafka"],
    "rabbitmq": ["rabbit mq"],
    "airflow": ["apache airflow"],
    "dagster": [],
    "prefect": [],
    "aws": ["amazon web services"],
    "aws s3": ["amazon s3", "s3"],
    "aws rds": ["amazon rds"],
    "aws glue": ["glue"],
    "aws lambda": ["lambda", "aws amplify"],
    "aws ec2": ["ec2"],
    "azure": ["microsoft azure", "azure app service", "azure blob storage", "azure functions"],
    "azure storage accounts": ["storage accounts", "azure storage"],
    "azure data factory": ["adf"],
    "azure devops": ["ado", "azure pipelines"],
    "microsoft entra id": ["entra id", "azure ad", "azure active directory"],
    "rbac": ["role-based access control", "azure rbac"],
    "azure virtual networks": ["virtual network", "vnet", "vnets"],
    "private endpoints": ["private endpoint", "private link"],
    "azure key vault": ["key vault"],
    "adls gen2": ["azure data lake storage gen2", "adls"],
    "azure monitor": ["azure monitor workbooks"],
    "log analytics": ["azure log analytics"],
    "azure policy": ["azure policies"],
    "azure cli": ["az cli"],
    "bicep": ["azure bicep"],
    "arm templates": ["arm template"],
    "google cloud": ["gcp", "google cloud platform", "google cloud platfoms"],
    "google pub/sub": ["cloud pub/sub", "pub/sub", "pubsub"],
    "cloud dataflow": ["google cloud dataflow", "apache beam", "dataflow"],
    "event hub": ["azure service bus", "event grid", "event hubs"],
    "event-driven integration": ["event-driven", "event driven"],
    "schema evolution": [],
    "schema validation": [],
    "data enrichment": [],
    "webhooks": ["web hooks", "webhook"],
    "json": ["semi-structured data"],
    "docker": ["dockerfile", "docker compose"],
    "webpack": ["vite", "gulp"],
    "swagger": ["openapi"],
    "firebase": ["firestore", "fcm"],
    "ga4": ["google analytics", "google analytics 4"],
    "google tag manager": ["gtm"],
    "airship": ["urban airship"],
    "google maps api": ["google maps", "maps sdk"],
    "podman": [],
    "kubernetes": ["k8s", "helm"],
    "aks": ["azure kubernetes service"],
    "eks": ["amazon eks"],
    "gke": ["google kubernetes engine"],
    "terraform": ["opentofu", "hcl"],
    "git": ["tfs", "team foundation server"],
    "github": ["github actions"],
    "jenkins": ["jenkins ci"],
    "ci/cd": ["cicd", "continuous integration", "continuous delivery"],
    "devops": ["devsecops"],
    "sre": ["site reliability engineering"],
    "microservices": ["microservice architecture"],
    "rest api": ["restful api", "rest apis", "restful apis"],
    "graphql": ["apollo graphql"],
    "powershell": ["pwsh"],
    "shell scripting": ["bash", "shell script", "unix shell"],
    "linux/unix": ["linux", "unix", "linux/unix administration"],
    "windows server": ["windows server administration"],
    "informatica powercenter": ["powercenter", "informatica powercenter administration"],
    "informatica iics": ["iics", "informatica intelligent cloud services"],
    "informatica idq": ["idq", "informatica data quality"],
    "informatica mdm": ["mdm", "informatica mdm administration"],
    "autosys": ["autosys workload automation"],
    "control-m": ["control m"],
    "splunk": [],
    "appdynamics": [],
    "dynatrace": [],
    "mlflow": [],
    "machine learning operations": ["mlops", "kubeflow"],
    "oauth 2.0": ["oauth2", "oauth"],
    "oidc": ["openid connect"],
    "saml": ["saml 2.0"],
    "jwt": ["json web token", "jwts"],
    "etl": ["extract transform load"],
    "elt": ["extract load transform"],
    "power bi": ["powerbi"],
    "tableau": [],
    "looker": ["looker studio"],
}

RELATED_SKILLS: Dict[str, List[str]] = {
    "python": ["fastapi", "django", "flask", "apache spark"],
    "java": ["spring boot"],
    ".net": ["c#", "asp.net", "entity framework"],
    "c#": [".net", "asp.net", "entity framework"],
    "sql": ["microsoft sql server", "postgresql", "mysql", "t-sql", "pl/sql", "snowflake", "bigquery", "redshift"],
    "apache spark": ["databricks", "delta lake"],
    "databricks": ["apache spark", "delta lake", "unity catalog"],
    "aws": ["aws s3", "aws rds", "aws glue", "aws lambda", "aws ec2", "redshift", "eks"],
    "azure": ["azure data factory", "azure devops", "microsoft entra id", "adls gen2", "aks", "bicep"],
    "google cloud": ["bigquery", "google pub/sub", "cloud dataflow", "gke"],
    "kubernetes": ["aks", "eks", "gke", "docker"],
    "ci/cd": ["github", "azure devops", "jenkins"],
    "react": ["next.js", "redux", "typescript", "javascript"],
    "node.js": ["typescript", "javascript"],
    "machine learning operations": ["mlflow", "docker", "kubernetes"],
}

NEGATIVE_PAIRS: FrozenSet[Tuple[str, str]] = frozenset({
    ("java", "javascript"),
    ("javascript", "java"),
    ("postgresql", "mysql"),
    ("mysql", "postgresql"),
})

SOFT_SKILLS: FrozenSet[str] = frozenset({
    "communication", "teamwork", "problem solving", "agile", "scrum",
})

_PROTECTED_COMPOUNDS: Tuple[str, ...] = (
    "ci/cd", "pl/sql", "t-sql", "node.js", "react.js", "react native",
    "vue.js", "next.js", "c++", "c#", ".net", "asp.net",
)

_BOILERPLATE_HEADERS_RE = re.compile(
    r"^(?:team,\s*culture|what you will be getting|benefits|perks|about us|equal opportunity)\b",
    re.IGNORECASE,
)
_PREFERRED_HEADER_RE = re.compile(
    r"^(?:preferred|nice[\s-]?to[\s-]?have|bonus|good[\s-]?to[\s-]?know|desired|optional)"
    r"(?:\s+(?:skills?|qualifications?|experience|requirements?))?\s*:?\s*$",
    re.IGNORECASE,
)
_MANDATORY_HEADER_RE = re.compile(
    r"^(?:required|mandatory|must[\s-]?have|qualifications?|requirements?|what you(?:'ll| will) need|key responsibilities)"
    r"(?:\s+(?:skills?|qualifications?|experience|requirements?))?\s*:?\s*$",
    re.IGNORECASE,
)
_META_LINE_RE = re.compile(
    r"^(?:location|work\s*mode|employment\s*type|salary|compensation|department|reporting|visa|clearance|job\s*id)\s*:",
    re.IGNORECASE,
)
_VERSION_TAIL_RE = re.compile(
    r"[\s._-]*v?(?:\d+|x)(?:[.\s]+(?:\d+|x)){0,3}(?:[-_ ]?(?:lts|ee|ce|pro|enterprise|beta|alpha|rc\d*))?$",
    re.IGNORECASE,
)
_NEGATION_PREFIX_RE = re.compile(r"(?:no|not|without|lack\s+of|zero|none|never)\s+(?:\w+\s+){0,4}$", re.IGNORECASE)
_NEGATION_SUFFIX_RE = re.compile(r"^(?:\s*,?\s*(?:no|not|none|zero)\s+(?:production\s+)?experience)", re.IGNORECASE)

_TECH_TOKEN_RE = re.compile(
    r"\b(?:"
    r"[A-Za-z0-9]+(?:[.#+][A-Za-z0-9]+){1,3}"
    r"|[A-Z]{2,6}(?:-[A-Z0-9]{1,5})?"
    r"|[A-Za-z]+(?:[A-Z][a-z0-9]+)+"
    r")\b"
)

_DATE_OR_VERSION_RE = re.compile(
    r"^(?:\d+(?:[.\-]\d+)*|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*[\s\-]?\d{0,4}|\d{2,4}[\s\-]?(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*)$",
    re.IGNORECASE,
)

_LEAD_TRAIL_JUNK_RE = re.compile(
    r"^(?:and|or|the|with|for|from|into|using|via|to|in|on|of|a|an|by)\b|\b(?:and|or|the|with|for|from|into|using|via|to|in|on|of)$",
    re.IGNORECASE,
)

_LEADING_ACTION_VERBS_RE = re.compile(
    r"^(?:migrate|migrating|validate|validating|implement|implementing|configure|configuring|"
    r"manage|managing|administer|administering|monitor|monitoring|automate|automating|"
    r"deploy|deploying|build|building|design|designing|develop|developing|maintain|maintaining|"
    r"support|supporting|integrate|integrating|audit|auditing|enforce|enforcing|coordinate|"
    r"experience\s+(?:with|in)|knowledge\s+of|proficiency\s+in|hands[\s-]?on\s+(?:with|in))\s+",
    re.IGNORECASE,
)

_DOTTED_ABBR_RE = re.compile(r"^(?:[a-z]{1,3}\.){2,}[a-z]{0,3}$")
_DEGREE_TOKEN_RE = re.compile(
    r"^(?:m\.?sc|b\.?sc|m\.?s|b\.?s|b\.?e|b\.?tech|m\.?tech|m\.?e|mba|mca|bca|phd|ph\.?d)$",
    re.IGNORECASE,
)
_HIGHER_DEGREE_RE = re.compile(
    r"\b(?:m\.?\s*sc\.?|m\.?\s*s\.?|m\.?\s*tech\.?|m\.?\s*e\.?|master(?:'s)?|mba|mca|ph\.?\s*d\.?|doctorate)\b",
    re.IGNORECASE,
)
_AMBIGUOUS_SHORT_TERMS: FrozenSet[str] = frozenset({
    "go", "js", "ts", "ado", "py", "ef", "ai", "ml",
})
_ALLOWED_DOTTED_SUFFIXES: Tuple[str, ...] = (".js", ".net", ".py", ".sql", ".io", ".ai")

_CHIP_NOISE_PHRASES = frozenset({
    "ms office", "gmail.com", "education detailsbtech it", "back-end", "front-end",
    "full-stack", "client-server", "client-side", "cross-browser", "cross-cutting",
    "object-oriented", "class-based", "model-view-controller", "responsive design",
    "error handling", "daily standups", "hands-on", "high-performance", "high-volume",
    "large-scale", "enterprise-grade", "role-based", "build quality", "backup strategies",
    "automating build", "dynamic queries", "chain-digital", "hospitality", "lotto-social",
    "play-to-win", "retail and shopping malls", "aja", "redu", "providers", "models",
    "functions", "deployment", "deploying", "deployed", "developing", "maintainability",
    "maintainable", "retrieval", "secure", "flexibility", "focusing on performance tuning",
    "for developing", "cd) pipelines", "and assets", "and deployments", "and leisure",
    "and dynamic sql queries",
})

_NON_SKILL_NOISE = frozenset({
    "and", "or", "the", "with", "for", "from", "into", "using", "via",
    "years", "year", "experience", "required", "preferred", "nice", "have",
    "must", "strong", "good", "team", "role", "work", "hybrid", "remote",
    "onsite", "full", "time", "part", "degree", "bachelor", "master", "phd",
    "responsibilities", "qualifications", "benefits", "salary", "compensation",
    "don't", "dont", "hesitate", "ask", "about", "net", "api", "apis",
    "ci", "cd", "ms", "ep", "ga", "sdk", "rest", "oidc", "saml", "jira",
})

_PROSE_WORDS = frozenset({
    "stays", "stay", "compatible", "supportable", "across", "applications",
    "systems", "remediation", "analyses", "analysis", "ensure", "ensuring",
    "responsible", "ability", "familiarity", "delivering", "maintaining",
    "building", "supporting", "working", "including", "such", "as", "which",
    "that", "this", "these", "those", "will", "should", "could", "would",
    "notifications", "information", "services", "solutions", "platform",
    "designed", "focusing", "tuning", "assets", "deployments", "leisure",
    "education", "details", "btech", "gmail", "http", "https", "www",
})


def _normalise_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", str(text or "")).lower()
    text = re.sub(r"-\s*\n\s*", "", text)
    text = re.sub(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b", " ", text)
    text = re.sub(r"\bhttps?://\S+\b", " ", text)
    for src, dst in TYPO_FIXES:
        text = text.replace(src, dst)
    return re.sub(r"\s+", " ", text).strip()


def _normalize_alias_key(text: str) -> str:
    """Normalize alias keys without running TYPO_FIXES so explicit keys don't collide."""
    t = unicodedata.normalize("NFKC", str(text or "")).lower().strip()
    return re.sub(r"\s+", " ", t)


def build_alias_lookup(
    extra_aliases: Optional[Dict[str, List[str]]] = None,
) -> Tuple[Dict[str, str], Dict[str, List[str]]]:
    merged: Dict[str, List[str]] = {k: list(v) for k, v in SKILL_ALIASES.items()}
    for canon, aliases in (extra_aliases or {}).items():
        c_norm = _normalize_alias_key(canon)
        if not c_norm:
            continue
        existing = set(merged.get(c_norm, []))
        for a in aliases or []:
            a_norm = _normalise_text(a)
            if a_norm and a_norm != c_norm:
                existing.add(a_norm)
        merged[c_norm] = sorted(existing)

    lookup: Dict[str, str] = {}
    for canon, aliases in merged.items():
        c_norm = _normalize_alias_key(canon)
        lookup[c_norm] = c_norm
        lookup[_normalise_text(canon)] = c_norm
        for alias in aliases:
            a_norm = _normalise_text(alias)
            if a_norm:
                lookup[a_norm] = c_norm
    return lookup, merged


_ALIAS_TO_CANONICAL, _MERGED_ALIASES = build_alias_lookup()
SKILL_ALIAS_LOOKUP: Dict[str, str] = _ALIAS_TO_CANONICAL
_PATTERN_CACHE: Dict[str, re.Pattern[str]] = {}


def _is_valid_skill_chip(value: str, lookup: Dict[str, str]) -> bool:
    low = _normalise_text(value).strip(" \t\r\n\"'`[]()-–—•|")
    if not low:
        return False
    if low in CHIP_EXCLUDED_SKILLS or low in _CHIP_NOISE_PHRASES:
        return False
    if low in lookup:
        return True
    if _DEGREE_TOKEN_RE.match(low) or _DOTTED_ABBR_RE.match(low):
        return False
    if "." in low and not low.endswith(_ALLOWED_DOTTED_SUFFIXES):
        return False
    if "@" in low or "http" in low or "www." in low or ")" in low or "(" in low:
        return False
    if _DATE_OR_VERSION_RE.match(low):
        return False
    if _LEAD_TRAIL_JUNK_RE.search(low):
        return False
    if low in _NON_SKILL_NOISE:
        return False
    if len(low) > 32:
        return False
    words = re.findall(r"[a-z0-9+#.]+", low)
    if not words or len(words) > 3:
        return False
    if any(w in _PROSE_WORDS for w in words):
        return False
    if all(re.fullmatch(r"\d+(?:\.\d+)?", w) for w in words):
        return False
    return True


def _is_structural_noise(phrase: str, lookup: Dict[str, str]) -> bool:
    """Reject prose fragments, clauses, dates, and ambiguous non-skill tokens."""
    low = _normalise_text(phrase).strip(" \t\r\n\"'`[]()-–—")
    if not low:
        return True
    if low in lookup:
        return False
    if not _is_valid_skill_chip(low, lookup):
        return True
    if re.search(r"[!?;:]", phrase) or (phrase.rstrip().endswith(".") and len(low.split()) >= 2):
        return True
    if len(low) <= 2 and low not in lookup:
        return True
    return False


def _build_term_pattern(term: str) -> re.Pattern[str]:
    norm_term = _normalise_text(term)
    cached = _PATTERN_CACHE.get(norm_term)
    if cached is not None:
        return cached
    escaped = re.escape(norm_term).replace(r"\.", r"[.\s]?").replace(r"/", r"[/\s]?")
    if norm_term in _AMBIGUOUS_SHORT_TERMS:
        prefix = r"(?<![a-z0-9./-])"
        suffix = r"(?![a-z0-9./-])"
    else:
        prefix = r"(?<![a-z0-9])" if norm_term[0].isalnum() else r"(?<!\w)"
        suffix = r"(?![a-z0-9])" if norm_term[-1].isalnum() else r"(?!\w)"
    compiled = re.compile(rf"{prefix}{escaped}{suffix}", flags=re.IGNORECASE)
    _PATTERN_CACHE[norm_term] = compiled
    return compiled


def _is_negated_match(norm_text: str, start: int, end: int) -> bool:
    prefix = norm_text[max(0, start - 48) : start]
    if _NEGATION_PREFIX_RE.search(prefix) is not None:
        return True
    suffix = norm_text[end : min(len(norm_text), end + 32)]
    return _NEGATION_SUFFIX_RE.search(suffix) is not None


def _has_positive_mention(norm_text: str, term: str) -> bool:
    if not norm_text or not term:
        return False
    pattern = _build_term_pattern(term)
    for match in pattern.finditer(norm_text):
        if not _is_negated_match(norm_text, match.start(), match.end()):
            return True
    return False


def _is_blocked_by_negative_pair(
    canon: str,
    norm_text: str,
    alias_map: Dict[str, List[str]],
) -> bool:
    for target, blocker in NEGATIVE_PAIRS:
        if canon == target:
            blocker_aliases = [blocker] + list(alias_map.get(blocker) or [])
            if any(_has_positive_mention(norm_text, b) for b in blocker_aliases if b):
                cleaned = norm_text
                for b in blocker_aliases:
                    if b:
                        cleaned = _build_term_pattern(b).sub(" ", cleaned)
                target_aliases = [canon] + list(alias_map.get(canon) or [])
                if not any(_has_positive_mention(cleaned, a) for a in target_aliases if a):
                    return True
    return False


def _canonical_skill(
    value: str,
    alias_lookup: Optional[Dict[str, str]] = None,
    log_unmapped: bool = False,
    seen_unmapped: Optional[Set[str]] = None,
    log_path: Path = DEFAULT_UNMAPPED_LOG,
    *,
    allow_open_vocab: bool = False,
) -> str:
    lookup = alias_lookup or _ALIAS_TO_CANONICAL
    raw = str(value or "").strip(" \t\r\n\"'`[]()-–—")
    cleaned = _normalise_text(raw).rstrip(".")
    if not cleaned or cleaned in CHIP_EXCLUDED_SKILLS:
        return ""
    if _DEGREE_TOKEN_RE.match(cleaned) or _DOTTED_ABBR_RE.match(cleaned):
        return ""
    if cleaned in lookup:
        canon = lookup[cleaned]
        return "" if canon in CHIP_EXCLUDED_SKILLS else canon
    if cleaned.startswith(".net "):
        return ".net"

    stripped = _VERSION_TAIL_RE.sub("", cleaned).strip(" .")
    if stripped in lookup:
        canon = lookup[stripped]
        return "" if canon in CHIP_EXCLUDED_SKILLS else canon
    if not allow_open_vocab:
        return ""
    if _is_structural_noise(raw, lookup):
        return ""

    if log_unmapped and stripped and not stripped.endswith(" years experience"):
        if seen_unmapped is None or stripped not in seen_unmapped:
            if seen_unmapped is not None:
                seen_unmapped.add(stripped)
            try:
                log_path.parent.mkdir(parents=True, exist_ok=True)
                with log_path.open("a", encoding="utf-8") as f:
                    f.write(json.dumps({"raw": raw, "normalized": stripped}) + "\n")
            except Exception:
                pass
    return stripped if _is_valid_skill_chip(stripped, lookup) else ""


def _find_skills(norm_text: str, alias_map: Optional[Dict[str, List[str]]] = None) -> List[str]:
    if not norm_text:
        return []
    catalog = alias_map or _MERGED_ALIASES
    candidates = [
        (canon, t)
        for canon, aliases in catalog.items()
        for t in ([canon] + list(aliases or []))
    ]
    candidates.sort(key=lambda pair: len(pair[1]), reverse=True)

    found: List[str] = []
    seen: Set[str] = set()
    for canon, term in candidates:
        if canon in seen or canon in CHIP_EXCLUDED_SKILLS:
            continue
        if _has_positive_mention(norm_text, term):
            if _is_blocked_by_negative_pair(canon, norm_text, catalog):
                continue
            found.append(canon)
            seen.add(canon)
    return found


def extract_dynamic_skills(text: str, alias_lookup: Dict[str, str]) -> Set[str]:
    """Extract only verified/known aliases or clean technical tokens for unseen stacks."""
    found: Set[str] = set()
    if not text:
        return found

    for m in _TECH_TOKEN_RE.finditer(text):
        raw = m.group(0).strip(".,:;()[]{}")
        low = _normalise_text(raw)
        if low in alias_lookup:
            canon = alias_lookup[low]
            if canon not in CHIP_EXCLUDED_SKILLS:
                found.add(canon)
        elif re.search(r"[.#+]", raw):
            canon = _canonical_skill(raw, alias_lookup=alias_lookup, allow_open_vocab=True)
            if canon and _is_valid_skill_chip(canon, alias_lookup):
                found.add(canon)
    return found


def extract_open_vocab_jd_skills(
    jd_text: str,
    known_skills: Set[str],
    alias_lookup: Dict[str, str],
) -> List[str]:
    """Promote known/canonicalized tokens plus safe unseen technical requirements from JDs."""
    discovered: List[str] = []
    seen: Set[str] = set(known_skills)
    jd_norm = _normalise_text(jd_text)

    for canon in sorted(extract_dynamic_skills(jd_text, alias_lookup)):
        if (
            canon
            and canon not in seen
            and _is_valid_skill_chip(canon, alias_lookup)
            and not _is_blocked_by_negative_pair(canon, jd_norm, _MERGED_ALIASES)
        ):
            seen.add(canon)
            discovered.append(canon)

    for line in re.split(r"[\r\n]+", str(jd_text or "")):
        norm_line = _normalise_text(line)
        if not norm_line or _META_LINE_RE.match(norm_line) or _BOILERPLATE_HEADERS_RE.match(norm_line):
            continue
        for chunk in re.split(r"[,;/|]|\band\b|\bor\b", norm_line):
            cand = _LEADING_ACTION_VERBS_RE.sub("", chunk.strip(" -–—••*()")).strip(" -–—••*()")
            if not 3 <= len(cand) <= 32:
                continue
            if any(k in cand for k in ("informatica", "administration", "scripting", "monitoring", "recovery", "webhook", "schema", "enrichment")):
                canon = _canonical_skill(cand, alias_lookup=alias_lookup, allow_open_vocab=True)
                if (
                    canon
                    and canon not in seen
                    and _is_valid_skill_chip(canon, alias_lookup)
                    and not _is_blocked_by_negative_pair(canon, norm_line, _MERGED_ALIASES)
                ):
                    seen.add(canon)
                    discovered.append(canon)
    return discovered


def _reconcile_skills(
    matched_skills: Optional[List[str]],
    missing_skills: Optional[List[str]],
    alias_lookup: Optional[Dict[str, str]] = None,
) -> Tuple[List[str], List[str]]:
    lookup = alias_lookup or _ALIAS_TO_CANONICAL
    matched_set: Set[str] = set()
    missing_set: Set[str] = set()
    for item in matched_skills or []:
        canon = _canonical_skill(str(item or ""), alias_lookup=lookup, allow_open_vocab=True)
        if canon and _is_valid_skill_chip(canon, lookup):
            matched_set.add(canon)
    for item in missing_skills or []:
        canon = _canonical_skill(str(item or ""), alias_lookup=lookup, allow_open_vocab=False)
        if canon and _is_valid_skill_chip(canon, lookup) and canon not in matched_set:
            missing_set.add(canon)
    return sorted(matched_set), sorted(missing_set)


def _extract_requirements_bucketed(
    jd_text: str,
    alias_map: Dict[str, List[str]],
    alias_lookup: Dict[str, str],
    resume_text: str = "",
) -> Dict[str, Any]:
    if not jd_text or not jd_text.strip():
        raise ValueError("Job description is empty.")
    jd_norm = _normalise_text(jd_text)
    resume_norm = _normalise_text(resume_text) if resume_text else ""
    preferred_lines: List[str] = []
    mandatory_lines: List[str] = []
    intro_lines: List[str] = []
    warnings: List[str] = []
    current_section = "mandatory"

    for idx, raw_line in enumerate(re.split(r"[\r\n]+", str(jd_text or ""))):
        norm_line = _normalise_text(raw_line)
        if not norm_line:
            continue
        if _BOILERPLATE_HEADERS_RE.match(norm_line):
            current_section = "ignore"
            continue
        if _META_LINE_RE.match(norm_line):
            continue
        if _PREFERRED_HEADER_RE.match(norm_line):
            current_section = "preferred"
            continue
        if _MANDATORY_HEADER_RE.match(norm_line):
            current_section = "mandatory"
            continue
        if current_section == "ignore":
            continue

        adv_match = re.search(r"\(([^)]*\b(?:advantage|bonus|optional|nice to have)\b[^)]*)\)", norm_line)
        if adv_match:
            preferred_lines.append(adv_match.group(1))
            norm_line = (norm_line[: adv_match.start()] + " " + norm_line[adv_match.end() :]).strip()

        pref_match = re.search(r"\bpreferred(?:\s+experience)?\s*[:\-]\s*(.+)", norm_line)
        if pref_match:
            preferred_lines.append(pref_match.group(1))
            prefix = norm_line[: pref_match.start()].strip()
            if prefix:
                mandatory_lines.append(prefix)
            continue
        if idx < 5:
            intro_lines.append(norm_line)
        if current_section == "preferred":
            preferred_lines.append(norm_line)
        else:
            mandatory_lines.append(norm_line)

    intro_blob = " ".join(intro_lines)
    title_match = re.search(r"\bposition\s*:\s*([^\n\r]+)", jd_norm)
    position_title = title_match.group(1).strip() if title_match else ""
    if ("data engineer" in position_title or "data engineer" in jd_norm[:300]) and (
        ".net developer" in intro_blob or "dotnet developer" in intro_blob
    ):
        warnings.append("JD intro mentions '.NET developer' while role is 'Data Engineer' (possible copy-paste typo).")

    preferred_text = "\n".join(preferred_lines)
    mandatory_text = "\n".join(mandatory_lines)
    mandatory_skills = set(_find_skills(mandatory_text, alias_map)) - CHIP_EXCLUDED_SKILLS if mandatory_text else set()
    preferred_skills = (set(_find_skills(preferred_text, alias_map)) - mandatory_skills) - CHIP_EXCLUDED_SKILLS if preferred_text else set()
    if warnings:
        mandatory_skills.discard(".net")

    for canon in extract_open_vocab_jd_skills(jd_text, mandatory_skills | preferred_skills, alias_lookup):
        if preferred_text and _has_positive_mention(preferred_text, canon) and not (
            mandatory_text and _has_positive_mention(mandatory_text, canon)
        ):
            preferred_skills.add(canon)
        else:
            mandatory_skills.add(canon)

    mandatory_canon = {
        _canonical_skill(s, alias_lookup=alias_lookup, allow_open_vocab=False)
        for s in mandatory_skills
    }
    mandatory_canon.discard("")
    mandatory_canon = {s for s in mandatory_canon if _is_valid_skill_chip(s, alias_lookup)}

    preferred_canon = {
        _canonical_skill(s, alias_lookup=alias_lookup, allow_open_vocab=False)
        for s in preferred_skills
    } - mandatory_canon
    preferred_canon.discard("")
    preferred_canon = {s for s in preferred_canon if _is_valid_skill_chip(s, alias_lookup)}

    other_reqs: List[str] = []
    has_bachelors = any(
        _has_positive_mention(jd_norm, a)
        for a in ["bachelor's degree", "bachelors degree", "b.tech", "btech", "b.e."]
    )
    has_higher_degree = bool(resume_norm and _HIGHER_DEGREE_RE.search(resume_norm))
    if has_bachelors and not has_higher_degree:
        other_reqs.append("bachelor's degree")
    has_masters = any(
        _has_positive_mention(jd_norm, a)
        for a in ["master's degree", "masters degree", "m.tech", "m.s."]
    )
    if has_masters and "bachelor" not in jd_norm and "b.tech" not in jd_norm and "or equivalent" not in jd_norm:
        other_reqs.append("master's degree")

    for value in re.findall(r"\b(\d{1,2}\+?)\s*(?:years?|yrs?)\s+(?:of\s+)?(?:relevant\s+)?experience\b", jd_norm):
        other_reqs.append(f"{value} years experience")

    return {
        "mandatory_skills": sorted(mandatory_canon),
        "preferred_skills": sorted(preferred_canon),
        "other_requirements": sorted(set(other_reqs)),
        "jd_warnings": warnings,
    }


def _requirement_evidence_norm(
    requirement: str,
    norm_resume: str,
    alias_map: Dict[str, List[str]],
    alias_lookup: Dict[str, str],
) -> bool:
    req_canon = _canonical_skill(requirement, alias_lookup=alias_lookup, allow_open_vocab=False)
    if not req_canon:
        return False
    aliases = [req_canon] + list(alias_map.get(req_canon) or [])
    if not any(_has_positive_mention(norm_resume, alias) for alias in aliases if alias):
        return False
    if _is_blocked_by_negative_pair(req_canon, norm_resume, alias_map):
        return False
    return True


def evaluate_skills_against_jd(
    resume_text: str,
    jd_text: str,
    buckets: Optional[Dict[str, Any]] = None,
    extra_aliases: Optional[Dict[str, List[str]]] = None,
    seen_unmapped: Optional[Set[str]] = None,
    skill_resolver_fn: Optional[Callable[[List[str], str], Dict[str, Any]]] = None,
) -> Tuple[List[str], List[str], List[str]]:
    alias_lookup, alias_map = build_alias_lookup(extra_aliases)
    buckets = buckets or _extract_requirements_bucketed(jd_text, alias_map, alias_lookup, resume_text)
    norm_resume = _normalise_text(resume_text)

    mandatory_set = {
        _canonical_skill(s, alias_lookup=alias_lookup, allow_open_vocab=False)
        for s in buckets["mandatory_skills"]
        if (s or "").strip()
    } - CHIP_EXCLUDED_SKILLS
    mandatory_set.discard("")

    preferred_set = (
        {
            _canonical_skill(s, alias_lookup=alias_lookup, allow_open_vocab=False)
            for s in buckets["preferred_skills"]
            if (s or "").strip()
        }
        - mandatory_set
        - CHIP_EXCLUDED_SKILLS
    )
    preferred_set.discard("")

    jd_skills = {s for s in (mandatory_set | preferred_set) if _is_valid_skill_chip(s, alias_lookup)}
    all_skills = sorted(jd_skills)

    matched: List[str] = []
    missing: List[str] = []
    for skill in all_skills:
        if _requirement_evidence_norm(skill, norm_resume, alias_map, alias_lookup):
            matched.append(skill)
        else:
            if skill not in alias_map and skill not in SOFT_SKILLS and not skill.endswith(" years experience"):
                _canonical_skill(
                    skill,
                    alias_lookup=alias_lookup,
                    log_unmapped=True,
                    seen_unmapped=seen_unmapped,
                    allow_open_vocab=False,
                )
            missing.append(skill)

    if skill_resolver_fn is not None and missing:
        resolved = skill_resolver_fn(list(missing), resume_text) or {}
        for item in resolved.get("matched_skills") or []:
            canon = _canonical_skill(str(item or ""), alias_lookup=alias_lookup, allow_open_vocab=False)
            if canon in jd_skills and canon not in matched:
                matched.append(canon)
        missing = [s for s in all_skills if s not in set(matched)]

    matched, missing = _reconcile_skills(matched, missing, alias_lookup)
    matched_set = {s for s in matched if s in jd_skills and _is_valid_skill_chip(s, alias_lookup)}
    missing_clean = sorted(jd_skills - matched_set)
    return sorted(matched_set), missing_clean, all_skills


def evaluate_resume(
    resume_text: str,
    jd_text: str,
    filename: str = "resume",
    threshold: int = 70,
    extra_aliases: Optional[Dict[str, List[str]]] = None,
    seen_unmapped: Optional[Set[str]] = None,
    skill_resolver_fn: Optional[Callable[[List[str], str], Dict[str, Any]]] = None,
    **kwargs,
) -> Dict[str, Any]:
    if not isinstance(resume_text, str) or not resume_text.strip():
        raise ValueError("Resume text is empty or could not be extracted.")
    if not isinstance(jd_text, str) or not jd_text.strip():
        raise ValueError("Job description is empty.")

    threshold = max(0, min(100, int(threshold)))
    alias_lookup, alias_map = build_alias_lookup(extra_aliases)
    candidate_name = extract_candidate_name(resume_text, filename)
    job_title = extract_job_title(jd_text)
    buckets = _extract_requirements_bucketed(jd_text, alias_map, alias_lookup, resume_text)
    matched, missing, requirements = evaluate_skills_against_jd(
        resume_text,
        jd_text,
        buckets=buckets,
        extra_aliases=extra_aliases,
        seen_unmapped=seen_unmapped,
        skill_resolver_fn=skill_resolver_fn,
    )

    norm_resume = _normalise_text(resume_text)
    matched_set = set(matched)
    mandatory_set = {
        s for s in (set(buckets["mandatory_skills"]) - CHIP_EXCLUDED_SKILLS)
        if _is_valid_skill_chip(s, alias_lookup)
    }
    preferred_set = {
        s for s in (set(buckets["preferred_skills"]) - CHIP_EXCLUDED_SKILLS)
        if _is_valid_skill_chip(s, alias_lookup)
    } - mandatory_set

    missing_mandatory = sorted(mandatory_set - matched_set)
    missing_preferred = sorted(preferred_set - matched_set)
    all_missing = sorted((mandatory_set | preferred_set) - matched_set)

    adjacent_matches: Dict[str, List[str]] = {}
    for miss in all_missing:
        related_sources = [
            src for src in RELATED_SKILLS.get(miss, [])
            if src not in matched_set and _requirement_evidence_norm(src, norm_resume, alias_map, alias_lookup)
        ]
        if related_sources:
            adjacent_matches[miss] = related_sources

    matched_mandatory = len(mandatory_set & matched_set)
    matched_preferred = len(preferred_set & matched_set)

    if mandatory_set and preferred_set:
        score = round(
            ((matched_mandatory / len(mandatory_set)) * 0.8 + (matched_preferred / len(preferred_set)) * 0.2) * 100,
            2,
        )
        weights_used = {"mandatory": 0.8, "preferred": 0.2}
    elif mandatory_set:
        score = round((matched_mandatory / len(mandatory_set)) * 100, 2)
        weights_used = {"mandatory": 1.0, "preferred": 0.0}
    elif preferred_set:
        score = round((matched_preferred / len(preferred_set)) * 100, 2)
        weights_used = {"mandatory": 0.0, "preferred": 1.0}
    else:
        score = 0.0
        weights_used = {"mandatory": 0.0, "preferred": 0.0}

    status = "PASS" if score >= threshold else "REJECT"
    payload_hash = hashlib.sha256(
        json.dumps(
            {
                "jd": _normalise_text(jd_text),
                "resume": norm_resume,
                "ruleset": RULESET_VERSION,
                "threshold": threshold,
                "extra_aliases": extra_aliases or {},
            },
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()

    summary_parts = [
        f"Mandatory gaps: {', '.join(missing_mandatory) or 'none'}",
        f"Preferred gaps: {', '.join(missing_preferred) or 'none'}",
    ]
    if buckets["other_requirements"]:
        summary_parts.append(f"Role/degree/tenure checks: {', '.join(buckets['other_requirements'])}")
    if adjacent_matches:
        adj_str = "; ".join(f"{k} (via {', '.join(v)})" for k, v in adjacent_matches.items())
        summary_parts.append(f"Adjacent overlap (informational): {adj_str}")

    return {
        "filename": filename,
        "candidate_name": candidate_name,
        "job_title": job_title,
        "match_score": score,
        "score_breakdown": {
            "matched_count": len(matched_set),
            "total_requirements": len(requirements),
            "mandatory_matched": matched_mandatory,
            "mandatory_total": len(mandatory_set),
            "preferred_matched": matched_preferred,
            "preferred_total": len(preferred_set),
            "weights_used": weights_used,
        },
        "threshold_used": threshold,
        "status": status,
        "matched_skills": matched,
        "missing_skills": all_missing,
        "all_missing_skills": all_missing,
        "missing_mandatory_skills": missing_mandatory,
        "missing_preferred_skills": missing_preferred,
        "adjacent_skills": adjacent_matches,
        "other_requirements": buckets["other_requirements"],
        "all_requirements": requirements,
        "ai_feedback": " | ".join(summary_parts),
        "ruleset_version": RULESET_VERSION,
        "input_hash": payload_hash,
    }


def evaluate_resumes_batch(
    resumes: List[Any],
    jd_text: str,
    threshold: int = 70,
    extra_aliases: Optional[Dict[str, List[str]]] = None,
    skill_resolver_fn: Optional[Callable[[List[str], str], Dict[str, Any]]] = None,
    **kwargs,
) -> List[Dict[str, Any]]:
    seen_unmapped: Set[str] = set()
    results = []
    for item in resumes or []:
        if isinstance(item, dict):
            text = item.get("resume_text") or item.get("text") or item.get("content") or ""
            filename = item.get("filename") or item.get("name") or "resume"
        elif isinstance(item, (tuple, list)) and len(item) >= 2:
            filename, text = item[0], item[1]
        else:
            continue
        results.append(
            evaluate_resume(
                str(text),
                jd_text,
                str(filename),
                threshold,
                extra_aliases=extra_aliases,
                seen_unmapped=seen_unmapped,
                skill_resolver_fn=skill_resolver_fn,
                **kwargs,
            )
        )
    return results


def _normalize_difficulty_label(raw: Any, default_diff: str) -> str:
    val = str(raw or "").strip().lower()
    if val in {"hard", "advanced"}:
        return "Hard"
    if val in {"medium", "midum", "intermediate"}:
        return "Medium"
    if val in {"easy", "basic"}:
        return "Easy"
    return default_diff


def sanitize_interview_questions(value: Any) -> Dict[str, List[Dict[str, str]]]:
    if not isinstance(value, dict):
        value = {}
    output: Dict[str, List[Dict[str, str]]] = {"basic": [], "intermediate": [], "advanced": []}
    defaults = {"basic": "Easy", "intermediate": "Medium", "advanced": "Hard"}
    for bucket, default_diff in defaults.items():
        for item in value.get(bucket, []) or []:
            if isinstance(item, str) and item.strip():
                output[bucket].append({
                    "question": item.strip(),
                    "skill": "Role & Stack",
                    "difficulty": default_diff,
                    "why_ask": "Assesses practical readiness.",
                })
            elif isinstance(item, dict) and str(item.get("question") or item.get("q") or "").strip():
                output[bucket].append({
                    "question": str(item.get("question") or item.get("q")).strip(),
                    "skill": str(item.get("skill") or item.get("topic") or "Role & Stack").strip(),
                    "difficulty": _normalize_difficulty_label(item.get("difficulty"), default_diff),
                    "why_ask": str(item.get("why_ask") or "Assesses practical readiness.").strip(),
                })
    return output


def generate_interview_questions(
    job_title: str,
    matched_skills: List[str],
    missing_skills: List[str],
    resume_text: str = "",
) -> Dict[str, List[Dict[str, str]]]:
    matched = matched_skills or ["core role skills"]
    missing = missing_skills or ["additional role requirements"]
    primary = matched[0]
    secondary = matched[1] if len(matched) > 1 else primary
    gap_primary = missing[0]

    return {
        "basic": [
            {
                "question": f"What is {primary}, and where have you used it most recently?",
                "skill": primary,
                "difficulty": "Easy",
                "why_ask": "Checks baseline familiarity and hands-on context.",
            },
            {
                "question": f"What are the core responsibilities of a {job_title}?",
                "skill": "Role knowledge",
                "difficulty": "Easy",
                "why_ask": "Checks alignment with role expectations.",
            },
        ],
        "intermediate": [
            {
                "question": f"Walk through a production issue you solved using {primary} and {secondary}.",
                "skill": f"{primary} & {secondary}",
                "difficulty": "Medium",
                "why_ask": "Verifies debugging depth and cross-stack execution.",
            },
            {
                "question": f"How would you ramp up on {', '.join(missing[:3])} in the first 30 days?",
                "skill": gap_primary,
                "difficulty": "Medium",
                "why_ask": "Assesses gap closure plan and learning velocity.",
            },
        ],
        "advanced": [
            {
                "question": f"How would you design, secure, and scale a {job_title} platform end-to-end?",
                "skill": "Architecture & Scale",
                "difficulty": "Hard",
                "why_ask": "Tests system design, security, and trade-off reasoning.",
            },
            {
                "question": f"Where do teams typically hit bottlenecks when migrating or modernizing {primary} workloads?",
                "skill": primary,
                "difficulty": "Hard",
                "why_ask": "Evaluates modernization and risk-mitigation judgment.",
            },
        ],
    }