from __future__ import annotations

import hashlib
import json
import os
import re
import unicodedata
from pathlib import Path
from typing import Any, Dict, FrozenSet, List, Optional, Set, Tuple

RULESET_VERSION = "ats-deterministic-4.1.0"
DEFAULT_UNMAPPED_LOG = Path(__file__).resolve().parent.parent / "logs" / "unmapped_skills.jsonl"

# ============================================================
# RESUME / JD TEXT EXTRACTION (INCLUDING PDF TABLES)
# ============================================================

def extract_text_from_file(file_path: str) -> str:
    """Extract text from PDF, DOCX or TXT files (including PDF tables)."""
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
                                for c in row
                                if c and c.strip()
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
            parts = [p.text for p in doc.paragraphs]

            for table in doc.tables:
                for row in table.rows:
                    for cell in row.cells:
                        parts.append(cell.text)

            return "\n".join(parts)
        except Exception as exc:
            raise ValueError(f"Could not read DOCX: {exc}") from exc

    raise ValueError("Unsupported file type. Use PDF, DOCX or TXT.")


def extract_candidate_name(text: str, filename: Optional[str] = None) -> str:
    """Extract candidate name from resume header lines, falling back to filename."""
    role_words = (
        "resume", "curriculum vitae", "architect", "engineer", "developer",
        "consultant", "manager", "lead", "analyst", "summary", "profile",
    )
    if text:
        for raw_line in text.splitlines()[:10]:
            line = re.sub(r"\s+", " ", raw_line.strip(" \t\r\n|•-–—"))
            if not line or "@" in line or "http" in line.lower() or any(ch.isdigit() for ch in line):
                continue
            low = line.lower()
            if any(k in low for k in role_words):
                continue
            if re.fullmatch(r"[A-Za-z][A-Za-z .'-]{1,60}", line) and 2 <= len(line.split()) <= 4:
                return line.title()

    if filename:
        stem = os.path.splitext(os.path.basename(filename))[0]
        stem = re.sub(r"[_\-]+", " ", stem)
        stem = re.sub(
            r"\b(resume|cv|azure|aws|gcp|cloud|architect|engineer|developer|sr|senior|jr|junior|lead)\b.*$",
            "",
            stem,
            flags=re.IGNORECASE,
        ).strip()
        words = [w for w in stem.split() if re.fullmatch(r"[A-Za-z'-]{2,}", w)]
        if 2 <= len(words) <= 3:
            return " ".join(w.capitalize() for w in words)

    return "Unknown Candidate"


# ============================================================
# CANONICAL SKILL CATALOGUE & ALIASES (VERSION-DEDUPLICATED)
# ============================================================

SKILL_ALIASES: Dict[str, List[str]] = {
    # Programming Languages
    "python": ["python", "python3", "python 3", "python 2", "py", "cpython", "pypy"],
    "java": ["java", "core java", "jdk", "jre", "jvm", "openjdk", "java 8", "java 11", "java 17", "java 21"],
    "javascript": ["javascript", "js", "ecmascript", "es5", "es6", "es2015", "es2015+", "es2020", "es2022", "esnext", "vanilla js"],
    "typescript": ["typescript", "ts", "typescriptlang"],
    "c": ["c language", "programming in c", "ansi c", "c99", "c11", "c17", "c23"],
    "c++": ["c++", "cpp", "c plus plus", "cxx", "c++11", "c++14", "c++17", "c++20", "c++23"],
    "c#": ["c#", "c sharp", "csharp", "cs"],
    "f#": ["f#", "f sharp", "fsharp"],
    "go": ["go", "golang", "go lang"],
    "rust": ["rust", "rustlang", "cargo"],
    "kotlin": ["kotlin", "kotlin multiplatform", "kmp", "kt"],
    "swift": ["swift", "apple swift", "swift 5", "swift 6"],
    "objective-c": ["objective-c", "objective c", "objc", "obj-c", "obj c"],
    "php": ["php", "php7", "php8", "php 7", "php 8"],
    "ruby": ["ruby", "rb", "ruby 3"],
    "ruby on rails": ["ruby on rails", "rails", "ror"],
    "scala": ["scala", "scala 2", "scala 3"],
    "r": ["r programming", "r language", "rlang", "rstudio"],
    "dart": ["dart", "dartlang"],
    "flutter": ["flutter", "flutter sdk"],
    "shell": ["bash", "shell scripting", "shell script", "zsh", "sh", "fish"],
    "powershell": ["powershell", "pwsh", "posh", "ps1"],
    "solidity": ["solidity", "sol"],
    "matlab": ["matlab", "octave"],
    "elixir": ["elixir", "ex"],
    "erlang": ["erlang", "erl"],
    "haskell": ["haskell", "ghc"],
    "clojure": ["clojure", "clj", "clojurescript"],
    "groovy": ["groovy", "apache groovy"],
    "perl": ["perl", "perl 5"],
    "lua": ["lua", "luajit"],

    # Web, Frameworks, Bundlers & .NET (versioned variants map to canonical base)
    "html": ["html", "html5", "xhtml"],
    "css": ["css", "css3"],
    "scss/sass": ["scss", "sass", "less", "stylus", "postcss"],
    "tailwind css": ["tailwind", "tailwindcss", "tailwind css"],
    "bootstrap": ["bootstrap", "bootstrap 4", "bootstrap 5"],
    "react.js": [
        "react", "react.js", "reactjs", "react js",
        "react 16", "react 17", "react 18", "react 19", "react 20",
    ],
    "create react app": ["create react app", "cra", "create-react-app"],
    "webpack": ["webpack", "webpack 5"],
    "vite": ["vite", "vitejs", "rollup", "rollup.js", "esbuild", "swc", "turbopack", "babel"],
    "react native": [
        "react native", "react-native", "reactnative", "rn", "expo",
        "react native 0.79.5", "0.79.5",
    ],
    "next.js": ["next.js", "nextjs", "next js", "next 13", "next 14", "next 15", "next 16"],
    "node.js": ["node.js", "nodejs", "node js", "node", "node 18", "node 20", "node 22", "deno", "bun"],
    "express.js": ["express", "express.js", "expressjs", "fastify", "koa", "hapi"],
    "nestjs": ["nestjs", "nest.js", "nest"],
    "angular": ["angular", "angularjs", "angular.js", "angular 16", "angular 17", "angular 18", "angular 19"],
    "vue.js": ["vue", "vue.js", "vuejs", "vue 2", "vue 3", "nuxt", "nuxt.js", "nuxtjs", "nuxt 3"],
    "svelte": ["svelte", "sveltekit", "svelte 4", "svelte 5"],
    "django": ["django", "drf", "django rest framework"],
    "flask": ["flask", "flask-restful"],
    "fastapi": ["fastapi", "fast api", "starlette", "pydantic"],
    "spring boot": ["spring boot", "springboot", "spring framework", "spring", "spring boot 2", "spring boot 3"],
    ".net": [
        ".net", "dotnet", "dot net", ".net core", ".net framework", ".net standard",
        ".net 5", ".net 6", ".net 7", ".net 8", ".net 9", ".net 10",
        "dotnet 8", "dot net 8",
    ],
    ".net maui": [".net maui", "maui", "xamarin", "xamarin.forms"],
    "asp.net": ["asp.net", "asp net", "aspnet", "aspnet mvc", "webforms"],
    "asp.net core": ["asp.net core", "asp net core", "aspnet core", ".net core web api", "minimal api"],
    "entity framework": ["entity framework", "ef", "ef core", "entity framework core", "ado.net", "dapper"],

    # Databases, Warehouses & Lakehouses
    "sql": ["sql", "structured query language", "ansi sql", "standard sql"],
    "mysql": ["mysql", "my sql", "mysql 8", "aurora mysql", "percona", "mariadb", "maria db"],
    "postgresql": ["postgresql", "postgres", "psql", "pg", "postgres 15", "postgres 16", "postgres 17", "aurora postgresql", "pgvector"],
    "sqlite": ["sqlite", "sqlite3"],
    "mongodb": ["mongodb", "mongo db", "mongo", "documentdb", "atlas"],
    "oracle database": ["oracle database", "oracle db", "oracle", "oracle 19c", "oracle 21c", "pl/sql", "plsql", "exadata"],
    "redis": ["redis", "radis", "valkey", "elasticache", "redis cluster"],
    "firebase": ["firebase", "firestore", "cloud firestore", "firebase auth", "supabase"],
    "fcm": ["fcm", "firebase cloud messaging"],
    "dynamodb": ["dynamodb", "dynamo db", "dynamo", "aws dynamodb"],
    "cassandra": ["cassandra", "scylla", "scylladb"],
    "microsoft sql server": [
        "sql server", "microsoft sql server", "mssql", "ms sql", "ms sql server",
        "t-sql", "tsql", "ms sql server 15", "sql server 15", "mssql 15",
        "microsoft sql server 15", "sql server 2019", "sql server 2022",
    ],
    "bigquery": ["bigquery", "big query", "google bigquery", "bq"],
    "snowflake": ["snowflake", "snowsql", "snowpark"],
    "redshift": ["redshift", "amazon redshift"],
    "databricks": ["databricks", "delta lake", "unity catalog"],
    "elasticsearch": ["elasticsearch", "elastic", "opensearch", "elk", "elk stack"],
    "clickhouse": ["clickhouse", "timescaledb", "influxdb"],
    "neo4j": ["neo4j", "cypher"],
    "duckdb": ["duckdb", "duck db"],

    # Identity & Auth Protocols
    "oauth 2.0": ["oauth 2.0", "oauth2", "oauth 2", "oauth"],
    "oidc": ["oidc", "openid connect", "open id connect", "openid"],
    "saml": ["saml", "saml 2.0", "saml2"],
    "jwt": ["jwt", "json web token", "jwks"],

    # Mobile Platforms & App Stores
    "android": ["android", "android sdk", "android 14", "android 15", "android 16", "api 35", "android api 35", "jetpack", "jetpack compose"],
    "ios": ["ios", "ipados", "ios sdk", "ios 26.2", "ios 26.2 sdk", "uikit", "swiftui", "xcode", "cocoapods", "spm"],
    "app store": ["app store", "apple app store"],
    "testflight": ["testflight"],
    "google play": ["google play", "google play store", "play console"],

    # Analytics, Tagging, Push & MarTech
    "ga4": ["ga4", "google analytics 4", "gtag"],
    "google analytics": ["google analytics", "ga"],
    "google tag manager": ["google tag manager", "gtm", "data layer", "datalayer"],
    "airship": ["airship", "airship notifications", "urban airship", "airship push"],
    "braze": ["braze", "appboy"],
    "onesignal": ["onesignal", "one signal"],
    "clevertap": ["clevertap", "clever tap"],
    "moengage": ["moengage"],
    "iterable": ["iterable"],
    "segment": ["segment", "twilio segment"],
    "mixpanel": ["mixpanel"],
    "amplitude": ["amplitude"],
    "posthog": ["posthog"],
    "appsflyer": ["appsflyer", "apps flyer"],
    "adjust": ["adjust"],
    "branch": ["branch.io", "branch metrics", "branch deep links"],
    "hubspot": ["hubspot"],
    "salesforce": ["salesforce", "sfdc"],
    "onetrust": ["onetrust", "consent management"],

    # Maps, Location & External APIs
    "google maps api": [
        "google maps api", "google maps", "maps sdk", "places api",
        "geocoding api", "routes api", "directions api",
    ],
    "mapbox": ["mapbox", "mapbox gl"],
    "stripe": ["stripe", "stripe api"],
    "twilio": ["twilio", "twilio api"],

    # AI / ML / Data Science
    "pandas": ["pandas", "polars"],
    "numpy": ["numpy", "scipy"],
    "scikit-learn": ["scikit-learn", "scikit learn", "sklearn"],
    "tensorflow": ["tensorflow", "tensor flow", "tf"],
    "pytorch": ["pytorch", "torch", "lightning", "pytorch lightning"],
    "keras": ["keras"],
    "opencv": ["opencv", "open cv"],
    "matplotlib": ["matplotlib"],
    "seaborn": ["seaborn"],
    "plotly": ["plotly"],
    "xgboost": ["xgboost"],
    "lightgbm": ["lightgbm"],
    "catboost": ["catboost"],
    "langchain": ["langchain", "langgraph", "llamaindex", "llama index"],
    "hugging face": ["hugging face", "huggingface", "hf"],
    "transformers": ["transformers", "hugging face transformers"],
    "generative ai": ["generative ai", "gen ai", "genai"],
    "large language models": ["large language models", "large language model", "llm", "llms"],
    "natural language processing": ["natural language processing", "nlp"],
    "computer vision": ["computer vision"],
    "deep learning": ["deep learning"],
    "machine learning": ["machine learning", "ml"],
    "artificial intelligence": ["artificial intelligence", "ai"],
    "neural networks": ["neural networks", "neural network"],
    "regression": ["regression", "linear regression", "logistic regression"],
    "classification": ["classification"],
    "clustering": ["clustering"],
    "recommendation systems": ["recommendation systems", "recommender systems"],
    "machine learning operations": ["mlops", "machine learning operations", "mlflow", "kubeflow", "wandb"],

    # Cloud, DevOps, Streaming & BI
    "aws": ["aws", "amazon web services", "aws cloud"],
    "aws ec2": ["aws ec2", "ec2", "amazon ec2"],
    "azure": ["azure", "microsoft azure", "ms azure", "azure cloud"],
    "azure devops": ["azure devops", "ado", "azdo", "azure pipelines"],
    "event hub": ["event hub", "event hubs", "azure event hubs", "service bus"],
    "event-driven integration": ["event-driven", "event driven", "event-driven integration"],
    "google cloud": ["google cloud", "gcp", "google cloud platform"],
    "ibm cloud": ["ibm cloud"],
    "docker": ["docker", "dockerfile", "docker compose", "docker-compose", "podman"],
    "kubernetes": ["kubernetes", "kubernates", "k8s", "aks", "eks", "gke", "helm"],
    "jenkins": ["jenkins"],
    "terraform": ["terraform", "opentofu", "tofu", "pulumi", "hcl"],
    "ansible": ["ansible"],
    "git": ["git"],
    "github": ["github", "github actions"],
    "gitlab": ["gitlab", "gitlab ci", "gitlab ci/cd"],
    "linux": ["linux"],
    "unix": ["unix"],
    "ci/cd": ["ci/cd", "cicd", "ci cd", "continuous integration", "continuous delivery", "continuous deployment"],
    "devops": ["devops", "development operations", "devsecops", "sre", "platform engineering"],
    "microservices": ["microservices", "microservice architecture", "microservice"],
    "rest api": ["rest api", "restful api", "rest apis", "web api", "rest", "restful"],
    "graphql": ["graphql", "apollo", "trpc"],
    "grpc": ["grpc", "protobuf"],
    "postman": ["postman", "insomnia"],
    "apache kafka": ["apache kafka", "kafka", "confluent", "rabbitmq"],
    "apache spark": ["apache spark", "spark", "pyspark"],
    "hadoop": ["hadoop", "hdfs", "yarn", "presto", "trino"],
    "hive": ["hive"],
    "airflow": ["airflow", "apache airflow", "dagster", "prefect"],
    "dbt": ["dbt", "dbt core", "dbt cloud", "data build tool"],
    "etl": ["etl", "extract transform load"],
    "power bi": ["power bi", "powerbi"],
    "tableau": ["tableau"],
    "looker": ["looker", "looker studio", "google data studio"],
    "excel": ["excel", "microsoft excel"],
    "streamlit": ["streamlit"],
    "jupyter": ["jupyter", "jupyter notebook"],
    "google colab": ["google colab", "colab"],

    # Practices & Core CS
    "data structures and algorithms": [
        "data structures and algorithms", "data structures", "algorithms", "dsa",
    ],
    "object-oriented programming": [
        "object-oriented programming", "object oriented programming", "oop",
    ],
    "problem solving": ["problem solving", "problem-solving"],
    "communication": ["communication", "communication skills"],
    "teamwork": ["teamwork", "team work", "collaboration"],
    "agile": ["agile", "agile methodology"],
    "scrum": ["scrum"],
    "unit testing": ["unit testing", "unit tests", "nunit", "junit", "jest", "vitest"],
    "pytest": ["pytest"],
    "selenium": ["selenium", "playwright", "cypress"],
}

# Adjacent/related skills (reported separately; NOT counted as exact matches or missing bloat)
RELATED_SKILLS: Dict[str, List[str]] = {
    ".net": ["c#", "asp.net", "asp.net core"],
    "microsoft sql server": ["sql", "postgresql"],
    "react.js": ["javascript", "typescript", "react native"],
    "react native": ["react.js", "javascript"],
    "ga4": ["google analytics"],
    "oauth 2.0": ["azure", "oidc"],
    "oidc": ["azure", "oauth 2.0"],
    "event hub": ["azure"],
    "aws ec2": ["aws"],
    "postgresql": ["sql", "microsoft sql server"],
}

NEGATIVE_PAIRS: FrozenSet[Tuple[str, str]] = frozenset({
    ("react native", "react.js"),
    ("java", "javascript"),
    ("javascript", "java"),
    ("c#", "c"),
    ("c++", "c"),
})

_STOP_CANDIDATES: FrozenSet[str] = frozenset({
    "and", "or", "the", "for", "with", "from", "into", "your", "our", "role",
    "team", "work", "experience", "years", "year", "skills", "required",
    "preferred", "strong", "ability", "knowledge", "using", "based", "plus",
    "must", "meet", "all", "every", "proposed", "candidate", "equivalent",
})

_VERSION_TAIL_RE = re.compile(
    r"[\s._-]*v?\d+(?:\.\d+){0,3}(?:[-_ ]?(?:lts|ee|ce|pro|enterprise|beta|alpha|rc\d*))?$",
    re.IGNORECASE,
)


def log_unmapped_skill(raw_skill: str, normalized_candidate: str, log_path: Path = DEFAULT_UNMAPPED_LOG) -> None:
    """Append unmapped/future skills to logs/unmapped_skills.jsonl for catalog review."""
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        record = json.dumps({"raw": raw_skill, "normalized": normalized_candidate})
        with log_path.open("a", encoding="utf-8") as f:
            f.write(record + "\n")
    except Exception:
        pass


# ============================================================
# NORMALIZATION & BOUNDARY-SAFE MATCHING
# ============================================================

def _normalise_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", str(text or "")).lower()
    replacements = (
        ("c sharp", "c#"),
        ("c plus plus", "c++"),
        ("node js", "node.js"),
        ("react js", "react.js"),
        ("scikit learn", "scikit-learn"),
        ("urban airship", "airship"),
        ("airship notifications", "airship"),
        ("kubernates", "kubernetes"),
        ("radis", "redis"),
    )
    for src, dst in replacements:
        text = text.replace(src, dst)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _alias_regex(term: str) -> re.Pattern[str]:
    norm_term = _normalise_text(term)
    escaped = re.escape(norm_term)
    escaped = escaped.replace(r"\.", r"[.\s]?")
    escaped = escaped.replace(r"\+", r"\+")
    return re.compile(rf"(?<![a-z0-9]){escaped}(?![a-z0-9])", flags=re.IGNORECASE)


_COMPILED_ALIASES: List[Tuple[str, re.Pattern[str]]] = sorted(
    [
        (canonical, _alias_regex(alias))
        for canonical, aliases in SKILL_ALIASES.items()
        for alias in ([canonical] + list(aliases))
    ],
    key=lambda pair: len(pair[0]),
    reverse=True,
)

_ALIAS_TO_CANONICAL: Dict[str, str] = {}
for _canonical, _aliases in SKILL_ALIASES.items():
    _ALIAS_TO_CANONICAL[_normalise_text(_canonical)] = _canonical
    for _alias in _aliases:
        _ALIAS_TO_CANONICAL[_normalise_text(_alias)] = _canonical


def _contains_term(text: str, term: str) -> bool:
    norm_text = _normalise_text(text)
    norm_term = _normalise_text(term)
    if not norm_text or not norm_term:
        return False
    return _alias_regex(norm_term).search(norm_text) is not None


def _canonical_skill(value: str, log_unmapped: bool = False) -> str:
    cleaned = _normalise_text(value)
    if not cleaned:
        return ""
    if cleaned in _ALIAS_TO_CANONICAL:
        return _ALIAS_TO_CANONICAL[cleaned]

    stripped = _VERSION_TAIL_RE.sub("", cleaned).strip()
    if stripped in _ALIAS_TO_CANONICAL:
        return _ALIAS_TO_CANONICAL[stripped]

    compact = stripped.replace(" ", "")
    if compact in _ALIAS_TO_CANONICAL:
        return _ALIAS_TO_CANONICAL[compact]

    if stripped.endswith("js") and len(stripped) > 3:
        stem = stripped[:-2]
        if stem in _ALIAS_TO_CANONICAL:
            return _ALIAS_TO_CANONICAL[stem]

    if log_unmapped and stripped and not stripped.endswith(" years experience"):
        log_unmapped_skill(value.strip(), stripped)

    return stripped or cleaned


def _find_skills(text: str) -> List[str]:
    norm_text = _normalise_text(text)
    if not norm_text:
        return []
    found: List[str] = []
    seen: Set[str] = set()
    for canonical, pattern in _COMPILED_ALIASES:
        if canonical in seen:
            continue
        if pattern.search(norm_text):
            found.append(canonical)
            seen.add(canonical)
    return found


_NOISE_OPEN_WORLD_TERMS: FrozenSet[str] = frozenset({
    "api", "apis", "sdk", "sdks", "store", "flight", "play", "hub", "ec2",
    "area technology api", "global experience api",
})


def _extract_open_world_jd_skills(jd_text: str) -> List[str]:
    """Strict open-world fallback for SDKs/APIs/stores not in SKILL_ALIASES."""
    candidates: List[str] = []
    seen: Set[str] = set()

    def _add(raw: str) -> None:
        cleaned = re.sub(r"\s+", " ", str(raw or "").strip(" \t\r\n•*-–—:;,()[]"))
        if not cleaned or len(cleaned) < 2 or len(cleaned) > 45:
            return
        if len(cleaned.split()) > 4 or re.search(
            r"\b(must|should|able|experience|maintain|support|ensure|reduce|area|technology|global|platform)\b",
            cleaned,
            re.I,
        ):
            return
        norm_cleaned = _normalise_text(cleaned)
        if norm_cleaned in _NOISE_OPEN_WORLD_TERMS:
            return
        canon = _canonical_skill(cleaned)
        if not canon or canon in _STOP_CANDIDATES or canon in _NOISE_OPEN_WORLD_TERMS:
            return
        key = canon if canon in SKILL_ALIASES else norm_cleaned
        if key not in seen:
            seen.add(key)
            candidates.append(canon if canon in SKILL_ALIASES else cleaned)

    for match in re.finditer(
        r"\b(?:[A-Z][a-z0-9+#.-]*\s+){1,2}(?:API|SDK|Store|Flight|Play|Hub|EC2)\b",
        str(jd_text or ""),
    ):
        _add(match.group(0))

    return candidates


def _reconcile_skills(
    matched_skills: Optional[List[str]],
    missing_skills: Optional[List[str]],
) -> Tuple[List[str], List[str]]:
    matched: List[str] = []
    missing: List[str] = []
    matched_keys: Set[str] = set()
    missing_keys: Set[str] = set()

    for item in matched_skills or []:
        canon = _canonical_skill(str(item or ""))
        if canon and canon not in matched_keys:
            matched.append(canon)
            matched_keys.add(canon)

    for item in missing_skills or []:
        canon = _canonical_skill(str(item or ""))
        if canon and canon not in matched_keys and canon not in missing_keys:
            missing.append(canon)
            missing_keys.add(canon)

    return sorted(matched), sorted(missing)


# ============================================================
# REQUIREMENT EXTRACTION & BUCKETED EVALUATION
# ============================================================

def _extract_requirements_bucketed(jd_text: str) -> Dict[str, List[str]]:
    if not jd_text or not jd_text.strip():
        raise ValueError("Job description is empty.")

    jd_lower = _normalise_text(jd_text)

    preferred_lines: List[str] = []
    mandatory_lines: List[str] = []
    for line in re.split(r"[\r\n]+", str(jd_text or "")):
        norm_line = _normalise_text(line)
        if not norm_line:
            continue
        pref_match = re.search(r"\bpreferred(?:\s+experience)?\s*[:\-]\s*(.+)", norm_line)
        if pref_match:
            preferred_lines.append(pref_match.group(1))
            prefix = norm_line[: pref_match.start()].strip()
            if prefix:
                mandatory_lines.append(prefix)
        else:
            mandatory_lines.append(norm_line)

    preferred_text = "\n".join(preferred_lines)
    mandatory_text = "\n".join(mandatory_lines) if mandatory_lines else jd_lower

    mandatory_skills = {_canonical_skill(s) or s for s in _find_skills(mandatory_text)}
    preferred_skills = {
        _canonical_skill(s) or s for s in _find_skills(preferred_text)
    } - mandatory_skills

    for item in _extract_open_world_jd_skills(jd_text):
        canon = _canonical_skill(item)
        if not canon:
            continue
        if preferred_text and _contains_term(preferred_text, canon) and not _contains_term(mandatory_text, canon):
            preferred_skills.add(canon)
        else:
            mandatory_skills.add(canon)

    other_reqs: List[str] = []
    general_requirements = {
        "bachelor's degree": ["bachelor's degree", "bachelors degree", "b.tech", "b.e."],
        "master's degree": ["master's degree", "masters degree", "m.tech", "m.s."],
    }
    for canon, aliases in general_requirements.items():
        if any(_contains_term(jd_lower, a) for a in aliases):
            other_reqs.append(canon)

    for value in re.findall(
        r"\b(\d{1,2}\+?)\s*(?:years?|yrs?)\s+(?:of\s+)?(?:relevant\s+)?experience\b",
        jd_lower,
    ):
        other_reqs.append(f"{value} years experience")

    return {
        "mandatory_skills": sorted(mandatory_skills),
        "preferred_skills": sorted(preferred_skills),
        "other_requirements": sorted(set(other_reqs)),
    }


def _requirement_evidence(requirement: str, resume_text: str) -> bool:
    resume = _normalise_text(resume_text)
    req_canon = _canonical_skill(requirement)

    if req_canon in SKILL_ALIASES:
        aliases = [req_canon] + SKILL_ALIASES[req_canon]
        if not any(_contains_term(resume, alias) for alias in aliases):
            return False
        for target, blocker in NEGATIVE_PAIRS:
            if req_canon == target:
                blocker_aliases = [blocker] + SKILL_ALIASES.get(blocker, [])
                if any(_contains_term(resume, b) for b in blocker_aliases) and not any(
                    _contains_term(resume, a) for a in SKILL_ALIASES[req_canon]
                ):
                    return False
        return True

    if req_canon == "bachelor's degree":
        return any(
            _contains_term(resume, t)
            for t in [
                "bachelor's degree", "bachelors degree", "b.tech", "b.e.",
                "bsc", "b.sc", "master's degree", "masters degree", "m.sc", "m.ca",
            ]
        )

    if req_canon.endswith(" years experience"):
        m = re.search(r"(\d+)\+?", req_canon)
        if not m:
            return False
        req_years = int(m.group(1))
        found_years = [
            int(y) for y in re.findall(r"\b(\d{1,2})\+?\s*(?:years?|yrs?)\b", resume)
        ]
        return any(y >= req_years for y in found_years)

    return _contains_term(resume, req_canon)


def evaluate_skills_against_jd(
    resume_text: str,
    jd_text: str,
) -> Tuple[List[str], List[str], List[str]]:
    """Return matched, missing, and all skill requirements (strictly NO truncation)."""
    buckets = _extract_requirements_bucketed(jd_text)
    all_skills = sorted(
        {
            _canonical_skill(s) or s
            for s in (set(buckets["mandatory_skills"]) | set(buckets["preferred_skills"]))
        }
    )

    matched: List[str] = []
    missing: List[str] = []
    for skill in all_skills:
        if _requirement_evidence(skill, resume_text):
            matched.append(skill)
        else:
            _canonical_skill(skill, log_unmapped=True)
            missing.append(skill)

    matched, missing = _reconcile_skills(matched, missing)
    all_set = set(all_skills)
    missing_set = (set(missing) | (all_set - set(matched))) - set(matched)
    missing = sorted(missing_set)

    assert set(matched).isdisjoint(set(missing))
    assert (set(matched) | set(missing)) == all_set
    return matched, missing, all_skills


def evaluate_resume(
    resume_text: str,
    jd_text: str,
    filename: str = "resume",
    threshold: int = 70,
    **kwargs,
) -> Dict[str, Any]:
    if not isinstance(resume_text, str) or not resume_text.strip():
        raise ValueError("Resume text is empty or could not be extracted.")
    if not isinstance(jd_text, str) or not jd_text.strip():
        raise ValueError("Job description is empty.")

    threshold = max(0, min(100, int(threshold)))
    candidate_name = extract_candidate_name(resume_text, filename)
    buckets = _extract_requirements_bucketed(jd_text)
    matched, missing, requirements = evaluate_skills_against_jd(resume_text, jd_text)

    matched_set = set(matched)
    missing_mandatory = [s for s in buckets["mandatory_skills"] if s not in matched_set]
    missing_preferred = [s for s in buckets["preferred_skills"] if s not in matched_set]
    all_missing = sorted((set(missing) | set(missing_mandatory) | set(missing_preferred)) - matched_set)

    adjacent_matches: Dict[str, List[str]] = {}
    for miss in all_missing:
        related_sources = [
            src
            for src in RELATED_SKILLS.get(miss, [])
            if _requirement_evidence(src, resume_text)
        ]
        if related_sources:
            adjacent_matches[miss] = related_sources

    total = len(requirements)
    score = round((len(matched) / total) * 100, 2) if total else 0.0
    status = "PASS" if score >= threshold else "REJECT"

    payload_hash = hashlib.sha256(
        f"{_normalise_text(jd_text)}<|>{_normalise_text(resume_text)}<|>{RULESET_VERSION}".encode(
            "utf-8"
        )
    ).hexdigest()

    return {
        "filename": filename,
        "candidate_name": candidate_name,
        "match_score": score,
        "threshold_used": threshold,
        "status": status,
        "matched_skills": matched,
        "missing_skills": all_missing,
        "missing_mandatory_skills": missing_mandatory,
        "missing_preferred_skills": missing_preferred,
        "adjacent_skills": adjacent_matches,
        "other_requirements": buckets["other_requirements"],
        "all_requirements": requirements,
        "ruleset_version": RULESET_VERSION,
        "input_hash": payload_hash,
    }


def evaluate_resumes_batch(
    resumes: List[Any],
    jd_text: str,
    threshold: int = 70,
    **kwargs,
) -> List[Dict[str, Any]]:
    results = []
    for item in resumes or []:
        if isinstance(item, dict):
            text = (
                item.get("resume_text")
                or item.get("text")
                or item.get("content")
                or ""
            )
            filename = item.get("filename") or item.get("name") or "resume"
        elif isinstance(item, (tuple, list)) and len(item) >= 2:
            filename, text = item[0], item[1]
        else:
            continue
        results.append(
            evaluate_resume(str(text), jd_text, str(filename), threshold, **kwargs)
        )
    return results


# ============================================================
# INTERVIEW QUESTION COMPATIBILITY EXPORTS FOR main.py
# ============================================================

def sanitize_interview_questions(value: Any) -> Dict[str, List[Dict[str, str]]]:
    if not isinstance(value, dict):
        value = {}
    output: Dict[str, List[Dict[str, str]]] = {
        "basic": [],
        "intermediate": [],
        "advanced": [],
    }
    defaults = {"basic": "Easy", "intermediate": "Medium", "advanced": "Hard"}
    for bucket, default_diff in defaults.items():
        items = value.get(bucket, [])
        if not isinstance(items, list):
            continue
        for item in items:
            if isinstance(item, str):
                q = item.strip()
                if q:
                    output[bucket].append({
                        "question": q,
                        "skill": "Role & Stack",
                        "difficulty": default_diff,
                        "why_ask": "Assesses practical readiness.",
                    })
            elif isinstance(item, dict):
                q = str(item.get("question") or item.get("q") or "").strip()
                if not q:
                    continue
                output[bucket].append({
                    "question": q,
                    "skill": str(item.get("skill") or item.get("topic") or "Role & Stack").strip()
                    or "Role & Stack",
                    "difficulty": str(item.get("difficulty") or default_diff).strip()
                    or default_diff,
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
    return {
        "basic": [
            {
                "question": f"What is {matched[0]}, and where have you used it?",
                "skill": matched[0],
                "difficulty": "Easy",
                "why_ask": "Checks baseline familiarity.",
            },
            {
                "question": f"What are the core responsibilities of a {job_title}?",
                "skill": "Role knowledge",
                "difficulty": "Easy",
                "why_ask": "Checks role alignment.",
            },
        ],
        "intermediate": [
            {
                "question": f"Walk through a production issue you solved with {matched[0]}.",
                "skill": matched[0],
                "difficulty": "Medium",
                "why_ask": "Checks hands-on debugging.",
            },
            {
                "question": f"How would you ramp up on {', '.join(missing[:3])}?",
                "skill": missing[0],
                "difficulty": "Medium",
                "why_ask": "Checks gap closure plan.",
            },
        ],
        "advanced": [
            {
                "question": f"How would you design and scale a {job_title} system end-to-end?",
                "skill": "Architecture & Scale",
                "difficulty": "Hard",
                "why_ask": "Checks system design trade-offs.",
            },
        ],
    }