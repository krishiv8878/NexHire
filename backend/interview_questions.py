from __future__ import annotations

import hashlib
import re
from typing import Dict, List, Optional, Pattern, Sequence, Set, Tuple

RULESET_VERSION = "ats-deterministic-6.3.0"

SKILL_PATTERNS: List[Tuple[str, str, List[str]]] = [
    ("python", "Python", [r"\bpython(?:\s*3(?:\.\d+)?)?\b", r"\bfastapi\b", r"\bdjango\b", r"\bflask\b"]),
    ("javascript", "JavaScript", [r"\bjavascript\b", r"\bes6\b", r"\becmascript\b"]),
    ("typescript", "TypeScript", [r"\btypescript\b", r"\btsx\b"]),
    ("java", "Java", [r"\bjava\b(?!script)", r"\bspring(?:\s+boot)?\b", r"\bjvm\b"]),
    ("csharp", "C# / .NET", [r"(?<![a-zA-Z0-9_])c#(?![a-zA-Z0-9_])", r"\bcsharp\b", r"\.net(?:\s*(?:core|framework|\d+))?\b", r"\bdotnet\b", r"\basp\.net\b", r"\bentity framework\b"]),
    ("c", "C", [r"(?<![a-zA-Z0-9_+#.])c(?:\s+(?:lang|language|compiler))?\b(?![a-zA-Z0-9_+#])", r"\bembedded\s+c\b", r"\bansi\s+c\b"]),
    ("cpp", "C++", [r"(?<![a-zA-Z0-9_])c\+\+(?![a-zA-Z0-9_])", r"\bcpp\b", r"\bcmake\b", r"\bstl\b"]),
    ("go", "Go", [r"\bgolang\b", r"\bgo\s+(?:lang|modules|routine|sdk)\b"]),
    ("rust", "Rust", [r"\brust\b", r"\bcargo\b"]),
    ("swift", "Swift", [r"\bswift\b", r"\bswiftui\b", r"\bxcode\b"]),
    ("kotlin", "Kotlin", [r"\bkotlin\b", r"\bjetpack compose\b"]),
    ("objc", "Objective-C", [r"\bobjective-c\b", r"\bobjc\b", r"\bcocoa\b"]),
    ("html_css", "HTML / CSS", [r"\bhtml5?\b", r"\bcss3?\b", r"\btailwind(?:css)?\b", r"\bsass\b", r"\bscss\b"]),
    ("react", "React JS", [r"\breact(?:\.?js)?\b(?!\s*native)", r"\bnext\.?js\b"]),
    ("react_native", "React Native", [r"\breact[\s-]?native\b"]),
    ("angular", "Angular / AngularJS", [r"\bangular(?:js)?\b"]),
    ("vue", "Vue.js", [r"\bvue(?:\.?js)?\b", r"\bnuxt\b"]),
    ("node", "Node.js", [r"\bnode(?:\.?js)?\b", r"\bexpress(?:\.?js)?\b"]),
    ("php", "PHP", [r"\bphp\b", r"\blaravel\b", r"\bsymfony\b"]),
    ("ruby", "Ruby", [r"\bruby\b", r"\brails\b", r"\bruby on rails\b"]),
    ("graphql", "GraphQL", [r"\bgraphql\b", r"\bapollo\b"]),
    ("ai_ml", "AI & Machine Learning", [
        r"\bartificial intelligence\b", r"\bmachine learning\b",
        r"\bdeep learning\b", r"\bnlp\b", r"\bllm\b", r"\bscikit-learn\b", r"\btensorflow\b", r"\bpytorch\b",
    ]),
    ("r", "R", [r"\br\s+(?:programming|language|studio)\b", r"\brstudio\b", r"\btidyverse\b", r"\bggplot2\b"]),
    ("julia", "Julia", [r"\bjulia\b"]),
    ("matlab", "MATLAB", [r"\bmatlab\b", r"\bsimulink\b"]),
    ("sas", "SAS", [r"\bsas\b"]),
    ("sql", "SQL", [r"\bsql\b", r"\btsql\b", r"\bpl/sql\b"]),
    ("sql_server", "MS SQL Server", [r"\b(?:ms\s*)?sql\s*server\b", r"\bmssql\b"]),
    ("postgres", "PostgreSQL", [r"\bpostgresql\b", r"\bpostgres\b", r"\bpsql\b"]),
    ("mysql", "MySQL", [r"\bmysql\b"]),
    ("bigquery", "BigQuery", [r"\bbig\s*query\b", r"\bgoogle bigquery\b"]),
    ("firebase", "Firebase", [r"\bfirebase\b", r"\bfirestore\b", r"\bfcm\b"]),
    ("google_maps_api", "Google Maps API", [r"\bgoogle maps(?:\s+api)?\b", r"\bmaps sdk\b", r"\bplaces api\b", r"\bgeocoding api\b"]),
    ("ga4", "Google Analytics 4 (GA4)", [r"\bga4\b", r"\bgoogle analytics(?:\s+4)?\b", r"\bgtag\b"]),
    ("gtm", "Google Tag Manager", [r"\bgoogle tag manager\b", r"\bgtm\b", r"\bdata\s*layer\b"]),
    ("airship", "Airship Notifications", [r"\bairship(?:\s+notifications?)?\b", r"\burban airship\b"]),
    ("oauth_oidc_saml", "OAuth 2.0 / OIDC / SAML", [r"\boauth(?:\s*2(?:\.0)?)?\b", r"\boidc\b", r"\bopenid connect\b", r"\bsaml\b"]),
    ("azure_devops", "Azure DevOps", [r"\bazure devops\b"]),
    ("event_hub", "Azure Event Hub", [r"\bevent\s*hubs?\b"]),
    ("aws_ec2", "AWS EC2", [r"\baws\s*ec2\b", r"\bec2\b"]),
    ("bash", "Bash / Shell", [r"\bbash\b", r"\bshell scripting\b", r"\bposix\b", r"\bzsh\b"]),
    ("powershell", "PowerShell", [r"\bpowershell\b", r"\bpwsh\b"]),
    ("groovy", "Groovy", [r"\bgroovy\b", r"\bjenkinsfile\b"]),
    ("lua", "Lua", [r"\blua\b", r"\bluajit\b"]),
    ("perl", "Perl", [r"\bperl\b"]),
    ("haskell", "Haskell", [r"\bhaskell\b", r"\bghc\b"]),
    ("elixir", "Elixir", [r"\belixir\b", r"\bphoenix\b"]),
    ("erlang", "Erlang", [r"\berlang\b", r"\botp\b"]),
    ("scala", "Scala", [r"\bscala\b", r"\bakka\b"]),
    ("clojure", "Clojure", [r"\bclojure\b"]),
    ("fsharp", "F#", [r"(?<![a-zA-Z0-9_])f#(?![a-zA-Z0-9_])", r"\bfsharp\b"]),
    ("ocaml", "OCaml", [r"\bocaml\b"]),
    ("lisp", "Common Lisp / Scheme", [r"\bcommon lisp\b", r"\blisp\b", r"\bscheme\b", r"\bracket\b"]),
    ("prolog", "Prolog", [r"\bprolog\b"]),
    ("dart", "Dart", [r"\bdart\b"]),
    ("flutter", "Flutter", [r"\bflutter\b"]),
    ("solidity", "Solidity", [r"\bsolidity\b", r"\bsmart contracts?\b", r"\bevm\b"]),
    ("vyper", "Vyper", [r"\bvyper\b"]),
    ("move", "Move", [r"\bmove\s+(?:lang|language|modules|vm)\b", r"\baptos\b", r"\bsui\b"]),
    ("cobol", "COBOL", [r"\bcobol\b", r"\bmainframe\b", r"\bjcl\b"]),
    ("abap", "SAP ABAP", [r"\babap\b"]),
    ("fortran", "Fortran", [r"\bfortran\b"]),
    ("delphi", "Delphi / Pascal", [r"\bdelphi\b", r"\bobject pascal\b", r"\bpascal\b"]),
    ("vbnet", "VB.NET", [r"\bvb\.?net\b", r"\bvisual basic\s*\.?net\b"]),
    ("snowflake", "Snowflake", [r"\bsnowflake\b", r"\bsnowpark\b", r"\bsnowpipe\b"]),
    ("databricks", "Databricks", [r"\bdatabricks\b", r"\bdelta lake\b", r"\bunity catalog\b"]),
    ("spark", "Apache Spark", [r"\bapache spark\b", r"\bpyspark\b", r"\bspark\b"]),
    ("kafka", "Apache Kafka", [r"\bapache kafka\b", r"\bkafka\b"]),
    ("terraform", "Terraform / IaC", [r"\bterraform\b", r"\bbicep\b", r"\barm templates?\b", r"\bopentofu\b"]),
    ("docker", "Docker", [r"\bdocker(?:\s+compose)?\b", r"\bdockerfile\b"]),
    ("kubernetes", "Kubernetes", [r"\bkubernetes\b", r"\bk8s\b", r"\bhelm\b"]),
    ("cloud", "Cloud (AWS / Azure / GCP)", [r"\baws\b", r"\bamazon web services\b", r"\bazure\b", r"\bgcp\b", r"\bgoogle cloud\b"]),
    ("dbt", "dbt", [r"\bdbt\b", r"\bdata build tool\b"]),
    ("airflow", "Airflow / Orchestration", [r"\bairflow\b", r"\bdagster\b", r"\bprefect\b"]),
]

QUESTION_BANK: Dict[str, List[Dict[str, str]]] = {
    "python": [
        {"difficulty": "Easy", "skill": "Python", "question": "How do lists, tuples, sets, and dicts differ in mutability, ordering, and lookup complexity in Python?"},
        {"difficulty": "Medium", "skill": "Python", "question": "How do context managers, generators, and `asyncio` handle I/O-bound workloads cleanly in Python?"},
        {"difficulty": "Hard", "skill": "Python", "question": "How do the GIL, multiprocessing vs. subinterpreters, and memory profiling guide CPU-bound Python services?"},
    ],
    "javascript": [
        {"difficulty": "Easy", "skill": "JavaScript", "question": "How do closures, lexical scope, and `const`/`let`/`var` differ in JavaScript?"},
        {"difficulty": "Medium", "skill": "JavaScript", "question": "How do the event loop, microtasks (`Promise`), and macrotasks determine execution order?"},
        {"difficulty": "Hard", "skill": "JavaScript", "question": "How do you diagnose memory leaks, prototype pollution, and bundle-size regressions in production JS?"},
    ],
    "typescript": [
        {"difficulty": "Easy", "skill": "TypeScript", "question": "What is the difference between `interface`, `type`, `unknown`, and `any` in TypeScript?"},
        {"difficulty": "Medium", "skill": "TypeScript", "question": "How do discriminated unions, generics, and type guards keep API boundaries safe?"},
        {"difficulty": "Hard", "skill": "TypeScript", "question": "How do `satisfies`, conditional/mapped types, and `strict` compiler flags affect build times and DX?"},
    ],
    "csharp": [
        {"difficulty": "Easy", "skill": "C# / .NET", "question": "What are the differences between value types, reference types, `IDisposable`, and `async`/`await` in .NET?"},
        {"difficulty": "Medium", "skill": "C# / .NET", "question": "How do dependency injection lifetimes, middleware pipelines, and EF Core tracking vs. `AsNoTracking()` work?"},
        {"difficulty": "Hard", "skill": "C# / .NET", "question": "How do you diagnose thread-pool starvation, GC pauses, and EF Core N+1 queries during .NET 8 upgrades?"},
    ],
    "react": [
        {"difficulty": "Easy", "skill": "React JS", "question": "How do props, state, keys, and `useEffect` dependency arrays control rendering in React?"},
        {"difficulty": "Medium", "skill": "React JS", "question": "When should you lift state, use context, or memoize (`useMemo`/`useCallback`/`React.memo`)?"},
        {"difficulty": "Hard", "skill": "React JS", "question": "How do you plan incremental React upgrades (e.g., CRA/Webpack to modern builds) without breaking production?"},
    ],
    "react_native": [
        {"difficulty": "Easy", "skill": "React Native", "question": "How does React Native bridge or communicate with native iOS and Android APIs?"},
        {"difficulty": "Medium", "skill": "React Native", "question": "How do you handle deep links, push notifications, and TestFlight / Google Play release pipelines?"},
        {"difficulty": "Hard", "skill": "React Native", "question": "How do you debug RN bridge/JSI bottlenecks, SDK target updates, and native crash symbolication?"},
    ],
    "node": [
        {"difficulty": "Easy", "skill": "Node.js", "question": "How does Node.js handle concurrent requests on a single-threaded event loop?"},
        {"difficulty": "Medium", "skill": "Node.js", "question": "How do streams, backpressure, and structured error middleware prevent memory spikes?"},
        {"difficulty": "Hard", "skill": "Node.js", "question": "How do you isolate blocking CPU work, trace latency across microservices, and manage zero-downtime restarts?"},
    ],
    "sql": [
        {"difficulty": "Easy", "skill": "SQL", "question": "How do `INNER`, `LEFT`, `EXISTS`, and window functions behave on NULLs and duplicates?"},
        {"difficulty": "Medium", "skill": "SQL", "question": "How do composite indexes, covering indexes, and SARGable predicates speed up queries?"},
        {"difficulty": "Hard", "skill": "SQL", "question": "How do you read execution plans to resolve deadlocks, lock escalation, and parameter sniffing?"},
    ],
    "sql_server": [
        {"difficulty": "Easy", "skill": "MS SQL Server", "question": "What are clustered vs. non-clustered indexes and transaction isolation levels in SQL Server?"},
        {"difficulty": "Medium", "skill": "MS SQL Server", "question": "How do Query Store, tempdb contention, and schema migrations behave in production?"},
        {"difficulty": "Hard", "skill": "MS SQL Server", "question": "How do you plan zero-downtime upgrades and index maintenance on multi-terabyte SQL Server instances?"},
    ],
    "ga4": [
        {"difficulty": "Easy", "skill": "Google Analytics 4 (GA4)", "question": "How does GA4's event-and-parameter model differ from legacy session-based analytics?"},
        {"difficulty": "Medium", "skill": "Google Analytics 4 (GA4)", "question": "How do you validate custom events, consent mode, and debug views before release?"},
        {"difficulty": "Hard", "skill": "Google Analytics 4 (GA4)", "question": "How do you reconcile GA4 attribution discrepancies and BigQuery export schemas?"},
    ],
    "gtm": [
        {"difficulty": "Easy", "skill": "Google Tag Manager", "question": "What are tags, triggers, variables, and the `dataLayer` in Google Tag Manager?"},
        {"difficulty": "Medium", "skill": "Google Tag Manager", "question": "How do you prevent duplicate firing, race conditions, and CSP violations in GTM?"},
        {"difficulty": "Hard", "skill": "Google Tag Manager", "question": "How do you govern GTM releases, server-side tagging, and consent enforcement across web/mobile?"},
    ],
    "ai_ml": [
        {"difficulty": "Easy", "skill": "AI & Machine Learning", "question": "How do train/validation/test splits, leakage, and precision/recall differ in practice?"},
        {"difficulty": "Medium", "skill": "AI & Machine Learning", "question": "How do you ground LLM/RAG outputs, evaluate hallucinations, and control token latency?"},
        {"difficulty": "Hard", "skill": "AI & Machine Learning", "question": "How do you monitor drift, version prompts/models, and fall back deterministically in production?"},
    ],
    "docker": [
        {"difficulty": "Easy", "skill": "Docker", "question": "How do images, containers, layers, and multi-stage builds differ in Docker?"},
        {"difficulty": "Medium", "skill": "Docker", "question": "How do you keep Docker images small, non-root, and free of leaked secrets?"},
        {"difficulty": "Hard", "skill": "Docker", "question": "How do you debug container networking, overlay DNS, and OOM-kills under burst traffic?"},
    ],
    "kubernetes": [
        {"difficulty": "Easy", "skill": "Kubernetes", "question": "How do Pods, Deployments, Services, and Ingress resources interact in Kubernetes?"},
        {"difficulty": "Medium", "skill": "Kubernetes", "question": "How do liveness/readiness probes, HPA, and PodDisruptionBudgets protect rolling updates?"},
        {"difficulty": "Hard", "skill": "Kubernetes", "question": "How do you troubleshoot Control Plane throttling, CoreDNS latency, and noisy-neighbor eviction?"},
    ],
    "bash": [
        {"difficulty": "Easy", "skill": "Bash / Shell", "question": "What is the difference between `>` and `>>`, and how do pipes (`|`) and exit codes (`$?`) work in Bash?"},
        {"difficulty": "Medium", "skill": "Bash / Shell", "question": "How do `[[ ... ]]` test expressions, arrays, and `find` + `xargs` handle filenames with spaces?"},
        {"difficulty": "Hard", "skill": "Bash / Shell", "question": "Why should production shell scripts use `set -euo pipefail` and double-quoted variables (`\"$var\"`), and how do subshells affect variable scope?"},
    ],
    "powershell": [
        {"difficulty": "Easy", "skill": "PowerShell", "question": "How does PowerShell's object-based pipeline differ from text-based Unix shells?"},
        {"difficulty": "Medium", "skill": "PowerShell", "question": "How do `Where-Object`, `Select-Object`, `ForEach-Object`, and hashtables transform data in PowerShell?"},
        {"difficulty": "Hard", "skill": "PowerShell", "question": "How do `CmdletBinding()`, `param()` validation attributes, and `$ErrorActionPreference = 'Stop'` make PowerShell automation resilient?"},
    ],
    "groovy": [
        {"difficulty": "Easy", "skill": "Groovy", "question": "How do closures, `GString` interpolation, and dynamic vs. `@CompileStatic` typing work in Groovy?"},
        {"difficulty": "Medium", "skill": "Groovy", "question": "How do Groovy collections (`each`, `collect`, `findAll`) and safe navigation (`?.`) simplify scripting?"},
        {"difficulty": "Hard", "skill": "Groovy", "question": "How do Declarative vs. Scripted Jenkins Pipelines in Groovy manage shared libraries and CPS serialization?"},
    ],
    "lua": [
        {"difficulty": "Easy", "skill": "Lua", "question": "How do Lua tables serve as both arrays and associative dictionaries, and how does 1-based indexing affect table length (`#`)?"},
        {"difficulty": "Medium", "skill": "Lua", "question": "How do coroutines (`coroutine.create`, `resume`, `yield`) and closures work in Lua?"},
        {"difficulty": "Hard", "skill": "Lua", "question": "How do metatables (`__index`, `__newindex`) implement OOP and prototypes in Lua, and how does Lua integrate with C via the Lua stack?"},
    ],
    "perl": [
        {"difficulty": "Easy", "skill": "Perl", "question": "What are Perl's three primary variable sigils (`$`, `@`, `%`), and why are `use strict;` and `use warnings;` essential?"},
        {"difficulty": "Medium", "skill": "Perl", "question": "How do scalar vs. list context and `my` vs. `local` variable scoping behave in Perl?"},
        {"difficulty": "Hard", "skill": "Perl", "question": "How do references, nested data structures, and regular expression capture groups/lookarounds work in Perl?"},
    ],
    "haskell": [
        {"difficulty": "Easy", "skill": "Haskell", "question": "What do purity, immutability, and lazy evaluation mean in Haskell?"},
        {"difficulty": "Medium", "skill": "Haskell", "question": "How do algebraic data types, pattern matching, and typeclasses (`Eq`, `Ord`, `Show`) work in Haskell?"},
        {"difficulty": "Hard", "skill": "Haskell", "question": "How do Functor, Applicative, and Monad typeclasses sequence computations, and how can laziness cause space leaks (`foldl` vs. `foldl'`)?"},
    ],
    "elixir": [
        {"difficulty": "Easy", "skill": "Elixir", "question": "How do pattern matching, immutability, and the pipe operator (`|>`) structure data transformations in Elixir?"},
        {"difficulty": "Medium", "skill": "Elixir", "question": "How do `Enum` vs. `Stream` and `with` expressions handle multi-step workflows in Elixir?"},
        {"difficulty": "Hard", "skill": "Elixir", "question": "How do BEAM lightweight processes, message passing, and OTP Supervisors achieve fault tolerance?"},
    ],
    "erlang": [
        {"difficulty": "Easy", "skill": "Erlang", "question": "How do single-assignment variables, pattern matching, and message passing (`!` and `receive`) work in Erlang?"},
        {"difficulty": "Medium", "skill": "Erlang", "question": "How do ETS tables, tail recursion, and hot code swapping work on the BEAM VM?"},
        {"difficulty": "Hard", "skill": "Erlang", "question": "How does the 'let it crash' philosophy work with OTP Supervisors, `GenServer`, and process links/monitors in Erlang?"},
    ],
    "scala": [
        {"difficulty": "Easy", "skill": "Scala", "question": "What is the difference between `val`, `var`, `def`, and `case class` in Scala?"},
        {"difficulty": "Medium", "skill": "Scala", "question": "How do traits, sealed traits, and pattern matching model domain states safely in Scala?"},
        {"difficulty": "Hard", "skill": "Scala", "question": "How do `Option`, `Either`, `Future`, and implicit/given conversions work in functional Scala and distributed pipelines?"},
    ],
    "clojure": [
        {"difficulty": "Easy", "skill": "Clojure", "question": "How do persistent immutable data structures (vectors, maps, sets) and Lisp S-expressions work in Clojure?"},
        {"difficulty": "Medium", "skill": "Clojure", "question": "How do lazy sequences (`map`, `filter`, `reduce`) and threading macros (`->`, `->>`) work in Clojure?"},
        {"difficulty": "Hard", "skill": "Clojure", "question": "How do `atom`, `ref` (Software Transactional Memory), and `agent` manage state safely across threads in Clojure?"},
    ],
    "fsharp": [
        {"difficulty": "Easy", "skill": "F#", "question": "How do discriminated unions, records, and exhaustive pattern matching eliminate null reference bugs in F#?"},
        {"difficulty": "Medium", "skill": "F#", "question": "How do pipe operators (`|>`), `Option`, and `Result` types structure railway-oriented programming in F#?"},
        {"difficulty": "Hard", "skill": "F#", "question": "How do computation expressions (`async { }`, `result { }`) and tail recursion work in F# on the .NET CLR?"},
    ],
    "ocaml": [
        {"difficulty": "Easy", "skill": "OCaml", "question": "How do Hindley-Milner type inference, algebraic data types, and pattern matching work in OCaml?"},
        {"difficulty": "Medium", "skill": "OCaml", "question": "How do signatures (`.mli` files), modules, and `option`/`result` types enforce encapsulation in OCaml?"},
        {"difficulty": "Hard", "skill": "OCaml", "question": "How do functors (parameterized modules) and tail-recursive functions structure large modular systems in OCaml?"},
    ],
    "lisp": [
        {"difficulty": "Easy", "skill": "Common Lisp / Scheme", "question": "What does homoiconicity ('code as data') mean in Lisp, and how do `car`, `cdr`, and `cons` manipulate lists?"},
        {"difficulty": "Medium", "skill": "Common Lisp / Scheme", "question": "How do lexical vs. dynamic scoping and higher-order functions work in Common Lisp / Scheme?"},
        {"difficulty": "Hard", "skill": "Common Lisp / Scheme", "question": "How do Lisp macros (`defmacro` / `syntax-rules`) differ from functions, and how do you avoid variable capture (hygienic macros / `gensym`)?"},
    ],
    "prolog": [
        {"difficulty": "Easy", "skill": "Prolog", "question": "How do facts, rules, unification, and backtracking answer queries in Prolog?"},
        {"difficulty": "Medium", "skill": "Prolog", "question": "How does recursion over lists (`[Head|Tail]`) and accumulator passing work in Prolog?"},
        {"difficulty": "Hard", "skill": "Prolog", "question": "How does the cut operator (`!`) control backtracking in Prolog, and what is the difference between green cuts and red cuts?"},
    ],
    "dart": [
        {"difficulty": "Easy", "skill": "Dart", "question": "How does Dart's sound null safety work, and what is the difference between `final` and `const`?"},
        {"difficulty": "Medium", "skill": "Dart", "question": "How do async streams, isolates, and serialization patterns work in Dart?"},
        {"difficulty": "Hard", "skill": "Dart", "question": "How do you profile allocation spikes and isolate communication overhead in Dart services?"},
    ],
    "flutter": [
        {"difficulty": "Easy", "skill": "Flutter", "question": "How do StatelessWidget, StatefulWidget, and the Widget/Element/RenderObject trees work in Flutter?"},
        {"difficulty": "Medium", "skill": "Flutter", "question": "How do state management, routing, and platform channels work in Flutter?"},
        {"difficulty": "Hard", "skill": "Flutter", "question": "How do you diagnose frame drops, shader jank, and memory leaks in Flutter?"},
    ],
    "solidity": [
        {"difficulty": "Easy", "skill": "Solidity", "question": "What are the differences between `storage`, `memory`, and `calldata` data locations in Solidity, and how do they affect gas costs?"},
        {"difficulty": "Medium", "skill": "Solidity", "question": "How do `external`, `public`, `internal`, and `private` visibility modifiers and custom errors work in Solidity?"},
        {"difficulty": "Hard", "skill": "Solidity", "question": "How do reentrancy attacks work on smart contracts, and how do Checks-Effects-Interactions and `ReentrancyGuard` prevent them?"},
    ],
    "vyper": [
        {"difficulty": "Easy", "skill": "Vyper", "question": "How does Vyper differ from Solidity in design philosophy (no inheritance, no function overloading, built-in bounds checking)?"},
        {"difficulty": "Medium", "skill": "Vyper", "question": "How do fixed-size arrays (`DynArray`), events, and interfaces work in Vyper?"},
        {"difficulty": "Hard", "skill": "Vyper", "question": "How do `@nonreentrant`, `@external`, and `@view` decorators enforce smart contract security on the EVM in Vyper?"},
    ],
    "move": [
        {"difficulty": "Easy", "skill": "Move", "question": "How does Move treat digital assets as linear resources that cannot be copied or implicitly discarded?"},
        {"difficulty": "Medium", "skill": "Move", "question": "How do modules, `signer` references, and global storage operators (`move_to`, `borrow_global`) work in Move?"},
        {"difficulty": "Hard", "skill": "Move", "question": "How do struct abilities (`copy`, `drop`, `store`, `key`) and Move's bytecode verifier prevent double-spending and reentrancy?"},
    ],
    "cobol": [
        {"difficulty": "Easy", "skill": "COBOL", "question": "What are the four divisions of a COBOL program (Identification, Environment, Data, Procedure) and their purpose?"},
        {"difficulty": "Medium", "skill": "COBOL", "question": "How do `PIC` clauses, `PERFORM` loops, and `EVALUATE` statements structure COBOL business logic?"},
        {"difficulty": "Hard", "skill": "COBOL", "question": "How do `COMP` and `COMP-3` (packed decimal) storage formats work in COBOL, and how do VSAM files handle indexed access?"},
    ],
    "abap": [
        {"difficulty": "Easy", "skill": "SAP ABAP", "question": "What is the difference between transparent tables, pooled tables, and cluster tables in the SAP ABAP Dictionary?"},
        {"difficulty": "Medium", "skill": "SAP ABAP", "question": "How do internal tables (`STANDARD`, `SORTED`, `HASHED`), `LOOP AT`, and field-symbols work in ABAP?"},
        {"difficulty": "Hard", "skill": "SAP ABAP", "question": "How do you optimize slow ABAP `SELECT` statements on SAP HANA (avoiding `SELECT *`, `FOR ALL ENTRIES`, and using CDS views)?"},
    ],
    "fortran": [
        {"difficulty": "Easy", "skill": "Fortran", "question": "How does column-major array ordering in Fortran affect loop nesting and cache performance?"},
        {"difficulty": "Medium", "skill": "Fortran", "question": "How do `module`s, `implicit none`, and whole-array operations simplify numerical Fortran code?"},
        {"difficulty": "Hard", "skill": "Fortran", "question": "How do `intent(in)`, `intent(out)`, `intent(inout)`, and OpenMP/MPI directives enable safe parallel scientific computing in Fortran?"},
    ],
    "delphi": [
        {"difficulty": "Easy", "skill": "Delphi / Pascal", "question": "How does Delphi manage object lifetimes (`Create` / `Free` / `try...finally`) compared to reference-counted interfaces?"},
        {"difficulty": "Medium", "skill": "Delphi / Pascal", "question": "How do properties, events (`TNotifyEvent`), and generic collections (`TList<T>`) work in Delphi?"},
        {"difficulty": "Hard", "skill": "Delphi / Pascal", "question": "How do VCL/FMX message loops and `TThread.Synchronize` / `TThread.Queue` safely update UI controls from background threads?"},
    ],
    "vbnet": [
        {"difficulty": "Easy", "skill": "VB.NET", "question": "What are the differences between `ByVal` and `ByRef`, and why is `Option Strict On` recommended in VB.NET?"},
        {"difficulty": "Medium", "skill": "VB.NET", "question": "How do `Module` vs. `Class`, `Shared` members, and `Try...Catch...Finally` work in VB.NET?"},
        {"difficulty": "Hard", "skill": "VB.NET", "question": "How do `Async`/`Await`, LINQ deferred execution, and `Using` blocks (`IDisposable`) prevent resource leaks in VB.NET?"},
    ],
}

_COMPILED_PATTERNS: List[Tuple[str, str, List[Pattern[str]]]] = [
    (key, label, [re.compile(pat, flags=re.IGNORECASE) for pat in pats])
    for key, label, pats in SKILL_PATTERNS
]

_EXTRA_ALIASES: Dict[str, str] = {
    "py": "python",
    "js": "javascript",
    "ts": "typescript",
    "c#": "csharp",
    ".net": "csharp",
    "dotnet": "csharp",
    "c++": "cpp",
    "cpp": "cpp",
    "golang": "go",
    "reactjs": "react",
    "react.js": "react",
    "next.js": "react",
    "nextjs": "react",
    "react-native": "react_native",
    "nodejs": "node",
    "node.js": "node",
    "mssql": "sql_server",
    "sql server": "sql_server",
    "postgres": "postgres",
    "postgresql": "postgres",
    "k8s": "kubernetes",
    "docker": "docker",
    "aws": "cloud",
    "azure": "cloud",
    "gcp": "cloud",
    "google cloud": "cloud",
    "oauth": "oauth_oidc_saml",
    "oauth 2.0": "oauth_oidc_saml",
    "oidc": "oauth_oidc_saml",
    "saml": "oauth_oidc_saml",
    "gtm": "gtm",
    "ga4": "ga4",
    "pwsh": "powershell",
    "f#": "fsharp",
    "vb.net": "vbnet",
}

_ALIAS_TO_KEY: Dict[str, str] = {}
for _key, _label, _ in SKILL_PATTERNS:
    _ALIAS_TO_KEY[_key.lower()] = _key
    _ALIAS_TO_KEY[_label.lower()] = _key
for _alias, _key in _EXTRA_ALIASES.items():
    _ALIAS_TO_KEY[_alias.lower()] = _key


def _normalize_difficulty(raw: str) -> str:
    val = str(raw or "").strip().lower()
    if val in {"hard", "advanced"}:
        return "Hard"
    if val in {"medium", "midum", "intermediate"}:
        return "Medium"
    return "Easy"


def _split_jd_sections(job_description: str) -> Tuple[str, str]:
    text = str(job_description or "")
    stop_match = re.search(
        r"^\s*(?:team,\s*culture|what you will be getting|benefits|perks|about us)\b",
        text,
        flags=re.IGNORECASE | re.MULTILINE,
    )
    if stop_match:
        text = text[: stop_match.start()]

    preferred_chunks: List[str] = []
    pattern = re.compile(
        r"(?:^|\n)\s*(?:preferred|nice[\s-]?to[\s-]?have|bonus(?:\s+points)?|optional)"
        r"(?:\s+(?:experience|qualifications|skills|requirements))?\s*[:\-]\s*(.+?)"
        r"(?=\n\s*(?:requirements|responsibilities|qualifications|benefits|perks|about us)\s*[:\-]|\Z)",
        flags=re.IGNORECASE | re.DOTALL,
    )

    last_end = 0
    mandatory_parts: List[str] = []
    for match in pattern.finditer(text):
        mandatory_parts.append(text[last_end : match.start()])
        preferred_chunks.append(match.group(1).strip())
        last_end = match.end()

    if not preferred_chunks:
        return text, ""

    mandatory_parts.append(text[last_end:])
    mandatory = "\n".join(part.strip() for part in mandatory_parts if part.strip()).strip()
    return mandatory, "\n".join(preferred_chunks).strip()


def _build_extended_skill_questions(skill_label: str) -> List[Dict[str, str]]:
    """Deterministic Easy, Medium, and Hard follow-up questions per detected skill."""
    return [
        {
            "difficulty": "Easy",
            "skill": skill_label,
            "why_ask": f"Checks foundational familiarity with {skill_label} concepts.",
            "question": f"What are the core building blocks and standard conventions of {skill_label} that every developer should know?",
        },
        {
            "difficulty": "Medium",
            "skill": skill_label,
            "why_ask": f"Evaluates day-to-day engineering quality and testing habits in {skill_label}.",
            "question": f"How do you structure error handling, logging, and automated unit tests in a {skill_label} codebase?",
        },
        {
            "difficulty": "Hard",
            "skill": skill_label,
            "why_ask": f"Tests production debugging, profiling, and scaling judgment for {skill_label}.",
            "question": f"How do you profile, diagnose performance bottlenecks, and scale a high-throughput {skill_label} service in production?",
        },
    ]


def extract_canonical_skills(text: str) -> List[str]:
    """Return deduplicated canonical skill labels detected in text."""
    content = str(text or "")
    if not content.strip():
        return []
    found: List[str] = []
    seen: Set[str] = set()
    for key, label, patterns in _COMPILED_PATTERNS:
        if key in seen:
            continue
        if any(pat.search(content) is not None for pat in patterns):
            seen.add(key)
            found.append(label)
    return found


def jd_questions_fingerprint(job_description: str, ruleset_version: str = RULESET_VERSION) -> str:
    normalized = re.sub(r"\s+", " ", str(job_description or "").strip().lower())
    payload = f"{normalized}|{ruleset_version}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def generate_jd_questions(
    job_description: str,
    prioritized_skills: Optional[Sequence[str]] = None,
    *,
    max_questions: Optional[int] = 30,
) -> List[Dict[str, str]]:
    """Stateless, deterministic round-robin question generator prioritizing mandatory JD skills."""
    if max_questions is not None and max_questions <= 0:
        return []

    mandatory_text, preferred_text = _split_jd_sections(job_description)
    priority_keys: Set[str] = set()
    for raw_skill in (prioritized_skills or []):
        token = str(raw_skill or "").strip().lower()
        if not token:
            continue
        priority_keys.add(token)
        mapped = _ALIAS_TO_KEY.get(token)
        if mapped:
            priority_keys.add(mapped)

    matched_entries: List[Tuple[str, str, int]] = []
    seen_keys: Set[str] = set()

    for key, label, patterns in _COMPILED_PATTERNS:
        if key in seen_keys:
            continue
        in_mandatory = any(pat.search(mandatory_text) is not None for pat in patterns)
        in_preferred = any(pat.search(preferred_text) is not None for pat in patterns)
        if not (in_mandatory or in_preferred):
            continue

        seen_keys.add(key)
        if key in priority_keys or label.lower() in priority_keys:
            tier = 0
        elif in_mandatory:
            tier = 1
        else:
            tier = 2
        matched_entries.append((key, label, tier))

    matched_entries.sort(key=lambda item: (item[2], item[1]))

    if not matched_entries:
        matched_entries = [("python", "Python", 1), ("sql", "SQL", 1)]

    easy_pools: List[List[Dict[str, str]]] = []
    medium_pools: List[List[Dict[str, str]]] = []
    hard_pools: List[List[Dict[str, str]]] = []
    seen_questions: Set[str] = set()

    for key, label, tier in matched_entries:
        skill_easy: List[Dict[str, str]] = []
        skill_medium: List[Dict[str, str]] = []
        skill_hard: List[Dict[str, str]] = []

        combined_source = list(QUESTION_BANK.get(key, [])) + _build_extended_skill_questions(label)
        priority_tag = "Mandatory" if tier < 2 else "Preferred"

        for item in combined_source:
            q_text = str(item.get("question") or "").strip()
            if not q_text:
                continue
            dedupe_key = q_text.lower()
            if dedupe_key in seen_questions:
                continue
            seen_questions.add(dedupe_key)

            difficulty = _normalize_difficulty(str(item.get("difficulty") or ""))
            why_ask = str(item.get("why_ask") or "").strip() or (
                f"Assesses {difficulty.lower()}-level readiness for {label}."
            )
            entry = {
                "difficulty": difficulty,
                "skill": label,
                "topic": label,
                "priority": priority_tag,
                "why_ask": why_ask,
                "question": q_text,
            }

            if difficulty == "Hard":
                skill_hard.append(entry)
            elif difficulty == "Medium":
                skill_medium.append(entry)
            else:
                skill_easy.append(entry)

        easy_pools.append(skill_easy)
        medium_pools.append(skill_medium)
        hard_pools.append(skill_hard)

    ordered: List[Dict[str, str]] = []
    for pools in (easy_pools, medium_pools, hard_pools):
        idx = 0
        while True:
            added = False
            for pool in pools:
                if idx < len(pool):
                    ordered.append(pool[idx])
                    added = True
                    if max_questions is not None and len(ordered) >= max_questions:
                        return ordered
            if not added:
                break
            idx += 1

    return ordered