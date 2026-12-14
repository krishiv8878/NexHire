import re
from typing import Dict, List

SKILL_PATTERNS = [
    # General-Purpose & Application Development
    ("python", "Python", [r"\bpython\b", r"\bfastapi\b", r"\bdjango\b", r"\bflask\b"]),
    ("javascript", "JavaScript", [r"\bjavascript\b", r"\bjs\b", r"\bes6\b"]),
    ("typescript", "TypeScript", [r"\btypescript\b", r"\bts\b"]),
    ("java", "Java", [r"\bjava\b(?!script)", r"\bspring\b", r"\bspring boot\b", r"\bjvm\b"]),
    ("csharp", "C# / .NET", [r"c#", r"\bcsharp\b", r"\.net\b", r"\bdotnet\b", r"\basp\.net\b", r"\bentity framework\b"]),
    ("c", "C", [r"(?<![a-zA-Z0-9+#])c(?![a-zA-Z0-9+#])", r"\bembedded c\b", r"\bansi c\b"]),
    ("cpp", "C++", [r"c\+\+", r"\bcpp\b", r"\bcmake\b", r"\bstl\b"]),
    ("go", "Go", [r"\bgolang\b", r"\bgo\b"]),
    ("rust", "Rust", [r"\brust\b", r"\bcargo\b"]),
    ("swift", "Swift", [r"\bswift\b", r"\bswiftui\b", r"\bxcode\b", r"\bios\b"]),
    ("kotlin", "Kotlin", [r"\bkotlin\b", r"\bjetpack compose\b", r"\bandroid\b"]),
    ("objc", "Objective-C", [r"\bobjective-c\b", r"\bobjc\b", r"\bcocoa\b"]),

    # Web & Frontend
    ("html_css", "HTML / CSS", [r"\bhtml\b", r"\bhtml5\b", r"\bcss\b", r"\bcss3\b", r"\btailwind\b", r"\bsass\b"]),
    ("react", "React JS", [r"\breact\b", r"\breact\.?js\b", r"\bnext\.?js\b"]),
    ("angular", "Angular / AngularJS", [r"\bangular\b", r"\bangularjs\b"]),
    ("vue", "Vue.js", [r"\bvue\b", r"\bvue\.?js\b", r"\bnuxt\b"]),
    ("node", "Node.js", [r"\bnode\b", r"\bnode\.?js\b", r"\bexpress\b"]),
    ("php", "PHP", [r"\bphp\b", r"\blaravel\b", r"\bsymfony\b"]),
    ("ruby", "Ruby", [r"\bruby\b", r"\brails\b", r"\bruby on rails\b"]),
    ("graphql", "GraphQL", [r"\bgraphql\b", r"\bapollo\b"]),

    # Data, AI & Scientific Computing
    ("ai_ml", "AI & Machine Learning", [
        r"\bai\b", r"\bartificial intelligence\b", r"\bmachine learning\b", r"\bml\b",
        r"\bdeep learning\b", r"\bnlp\b", r"\bllm\b", r"\bscikit-learn\b", r"\btensorflow\b", r"\bpytorch\b"
    ]),
    ("r", "R", [r"(?<![a-zA-Z0-9])r(?![a-zA-Z0-9])", r"\brstudio\b", r"\btidyverse\b", r"\bggplot2\b"]),
    ("julia", "Julia", [r"\bjulia\b"]),
    ("matlab", "MATLAB", [r"\bmatlab\b", r"\bsimulink\b"]),
    ("sas", "SAS", [r"\bsas\b"]),
    ("sql", "SQL", [r"\bsql\b", r"\bpostgresql\b", r"\bmysql\b", r"\bpostgres\b", r"\btsql\b", r"\bpl/sql\b"]),

    # Systems, Embedded & Low-Level
    ("assembly", "Assembly", [r"\bassembly\b", r"\basm\b", r"\bx86\b", r"\barm64\b"]),
    ("zig", "Zig", [r"\bzig\b"]),
    ("nim", "Nim", [r"\bnim\b"]),
    ("crystal", "Crystal", [r"\bcrystal\b"]),
    ("mojo", "Mojo", [r"\bmojo\b"]),

    # Shell, Scripting & DevOps
    ("bash", "Bash / Shell", [r"\bbash\b", r"\bshell scripting\b", r"\bposix\b", r"\bzsh\b"]),
    ("powershell", "PowerShell", [r"\bpowershell\b", r"\bpwsh\b"]),
    ("groovy", "Groovy", [r"\bgroovy\b", r"\bjenkinsfile\b"]),
    ("lua", "Lua", [r"\blua\b", r"\bluajit\b"]),
    ("perl", "Perl", [r"\bperl\b"]),

    # Functional & Academic
    ("haskell", "Haskell", [r"\bhaskell\b", r"\bghc\b"]),
    ("elixir", "Elixir", [r"\belixir\b", r"\bphoenix\b"]),
    ("erlang", "Erlang", [r"\berlang\b", r"\botp\b"]),
    ("scala", "Scala", [r"\bscala\b", r"\bakka\b", r"\bspark\b"]),
    ("clojure", "Clojure", [r"\bclojure\b"]),
    ("fsharp", "F#", [r"f#", r"\bfsharp\b"]),
    ("ocaml", "OCaml", [r"\bocaml\b"]),
    ("lisp", "Common Lisp / Scheme", [r"\bcommon lisp\b", r"\blisp\b", r"\bscheme\b", r"\bracket\b"]),
    ("prolog", "Prolog", [r"\bprolog\b"]),

    # Mobile & Smart Contracts
    ("dart", "Dart / Flutter", [r"\bdart\b", r"\bflutter\b"]),
    ("solidity", "Solidity", [r"\bsolidity\b", r"\bethereum\b", r"\bsmart contracts?\b", r"\bevm\b"]),
    ("vyper", "Vyper", [r"\bvyper\b"]),
    ("move", "Move", [r"\bmove\b", r"\baptos\b", r"\bsui\b"]),

    # Enterprise & Legacy
    ("cobol", "COBOL", [r"\bcobol\b", r"\bmainframe\b", r"\bjcl\b"]),
    ("abap", "SAP ABAP", [r"\babap\b", r"\bsap\b"]),
    ("fortran", "Fortran", [r"\bfortran\b"]),
    ("delphi", "Delphi / Pascal", [r"\bdelphi\b", r"\bobject pascal\b", r"\bpascal\b"]),
    ("vbnet", "VB.NET", [r"\bvb\.net\b", r"\bvisual basic\b", r"\bvba\b"]),
]

QUESTION_BANK: Dict[str, List[Dict[str, str]]] = {
    "python": [
        {"difficulty": "Easy", "skill": "Python", "question": "What is Python, and how do dynamic typing and interpreted execution affect development and runtime speed?"},
        {"difficulty": "Easy", "skill": "Python", "question": "What are the differences between a list, a tuple, a set, and a dictionary in Python, and when is each used?"},
        {"difficulty": "Easy", "skill": "Python", "question": "What is the difference between `==` and `is` in Python?"},
        {"difficulty": "Easy", "skill": "Python", "question": "How do `*args`, `**kwargs`, and lambda functions work in Python?"},
        {"difficulty": "Easy", "skill": "Python", "question": "How do `try`, `except`, `else`, and `finally` work in Python exception handling?"},
        {"difficulty": "Easy", "skill": "Python", "question": "What are list comprehensions and dictionary comprehensions, and when should you avoid nesting them?"},
        {"difficulty": "Midum", "skill": "Python", "question": "How do context managers (`with` statement and `__enter__`/`__exit__`) prevent resource leaks in Python?"},
        {"difficulty": "Midum", "skill": "Python", "question": "What is the difference between shallow copy (`copy.copy`) and deep copy (`copy.deepcopy`) on nested objects?"},
        {"difficulty": "Midum", "skill": "Python", "question": "How do `@classmethod`, `@staticmethod`, and instance methods differ in Python classes?"},
        {"difficulty": "Midum", "skill": "Python", "question": "How do Python modules, packages, `__init__.py`, and virtual environments isolate project dependencies?"},
        {"difficulty": "Hard", "skill": "Python", "question": "How do iterators and generators (`yield`) work internally, and how do they save memory on large data streams?"},
        {"difficulty": "Hard", "skill": "Python", "question": "How do Python decorators work under the hood, and why is `functools.wraps` important?"},
        {"difficulty": "Hard", "skill": "Python", "question": "How does Python manage memory (reference counting + generational cyclic GC), and what creates reference cycles?"},
        {"difficulty": "Hard", "skill": "Python", "question": "What is the Global Interpreter Lock (GIL), and when should you choose `asyncio`, `threading`, or `multiprocessing`?"},
    ],
    "ai_ml": [
        {"difficulty": "Easy", "skill": "AI & Machine Learning", "question": "Why is Python the primary language used for AI and Machine Learning development?"},
        {"difficulty": "Easy", "skill": "AI & Machine Learning", "question": "What is supervised learning, and how do classification and regression tasks differ?"},
        {"difficulty": "Easy", "skill": "AI & Machine Learning", "question": "What is the difference between supervised, unsupervised, and reinforcement learning?"},
        {"difficulty": "Easy", "skill": "AI & Machine Learning", "question": "What are overfitting and underfitting, and how do train/validation/test splits help detect them?"},
        {"difficulty": "Midum", "skill": "AI & Machine Learning", "question": "What is standardization (Z-score scaling), and how does it differ from min-max normalization?"},
        {"difficulty": "Midum", "skill": "AI & Machine Learning", "question": "How does k-fold cross-validation work, and when should you use stratified folds?"},
        {"difficulty": "Midum", "skill": "AI & Machine Learning", "question": "How do decision trees, Random Forests, and Gradient Boosted Trees (XGBoost/LightGBM) differ in training and variance?"},
        {"difficulty": "Hard", "skill": "AI & Machine Learning", "question": "What is data leakage in ML preprocessing, and why must standardization be fit only on the training set?"},
        {"difficulty": "Hard", "skill": "AI & Machine Learning", "question": "Why can accuracy be misleading on imbalanced datasets, and how do precision, recall, F1-score, and ROC-AUC help?"},
        {"difficulty": "Hard", "skill": "AI & Machine Learning", "question": "Explain the bias-variance tradeoff and how L1 (Lasso) vs. L2 (Ridge) regularization affect model parameters."},
    ],
    "csharp": [
        {"difficulty": "Easy", "skill": "C# / .NET", "question": "What are C# and .NET, and how do the CLR and JIT compiler execute code?"},
        {"difficulty": "Easy", "skill": "C# / .NET", "question": "What is the difference between value types (`struct`, `int`) and reference types (`class`, `string`) in C#?"},
        {"difficulty": "Easy", "skill": "C# / .NET", "question": "What is the difference between an interface and an abstract class in C#?"},
        {"difficulty": "Midum", "skill": "C# / .NET", "question": "How do `Transient`, `Scoped`, and `Singleton` service lifetimes differ in ASP.NET Core Dependency Injection?"},
        {"difficulty": "Midum", "skill": "C# / .NET", "question": "How does middleware execution order work in the ASP.NET Core HTTP request pipeline?"},
        {"difficulty": "Hard", "skill": "C# / .NET", "question": "How do `async` and `await` work in C#, and why can `.Result` or `.Wait()` cause deadlocks?"},
        {"difficulty": "Hard", "skill": "C# / .NET", "question": "What is deferred execution in LINQ, and how does `IEnumerable<T>` differ from `IQueryable<T>` in Entity Framework?"},
        {"difficulty": "Hard", "skill": "C# / .NET", "question": "How does the .NET Garbage Collector manage Gen 0, Gen 1, and Gen 2 heaps, and when should you implement `IDisposable`?"},
    ],
    "java": [
        {"difficulty": "Easy", "skill": "Java", "question": "What is the difference between JDK, JRE, and JVM?"},
        {"difficulty": "Easy", "skill": "Java", "question": "What is the difference between `==` and `equals()`, and why must `hashCode()` stay consistent with `equals()`?"},
        {"difficulty": "Midum", "skill": "Java", "question": "How do `ArrayList`, `LinkedList`, and `HashMap` differ in performance and internal data structures?"},
        {"difficulty": "Midum", "skill": "Java", "question": "How do Java Streams (`map`, `filter`, `collect`) and `Optional` reduce boilerplate and null pointer bugs?"},
        {"difficulty": "Hard", "skill": "Java", "question": "How does `HashMap` resolve hash collisions in Java 8+ (buckets, linked lists, and red-black trees)?"},
        {"difficulty": "Hard", "skill": "Java", "question": "What guarantees do `volatile` and `synchronized` provide in the Java Memory Model?"},
    ],
    "javascript": [
        {"difficulty": "Easy", "skill": "JavaScript", "question": "What are the differences between `var`, `let`, and `const` regarding scope and hoisting?"},
        {"difficulty": "Easy", "skill": "JavaScript", "question": "What is a closure in JavaScript, and how is it used in real applications?"},
        {"difficulty": "Midum", "skill": "JavaScript", "question": "How do `Promise` and `async/await` handle asynchronous code and error propagation?"},
        {"difficulty": "Midum", "skill": "JavaScript", "question": "How do event bubbling, event capturing, and event delegation work in the DOM?"},
        {"difficulty": "Hard", "skill": "JavaScript", "question": "How do the JavaScript Event Loop, Call Stack, Microtask Queue, and Macrotask Queue execute tasks in order?"},
        {"difficulty": "Hard", "skill": "JavaScript", "question": "How does `this` binding work in regular functions vs. arrow functions, `call`, `apply`, and `bind`?"},
    ],
    "typescript": [
        {"difficulty": "Easy", "skill": "TypeScript", "question": "What is the difference between `interface` and `type` in TypeScript?"},
        {"difficulty": "Midum", "skill": "TypeScript", "question": "How do `any`, `unknown`, and `never` differ in TypeScript's type system?"},
        {"difficulty": "Hard", "skill": "TypeScript", "question": "How do generics, type guards, and utility types (`Partial`, `Pick`, `Omit`, `Record`) enforce compile-time safety?"},
    ],
    "react": [
        {"difficulty": "Easy", "skill": "React JS", "question": "What is the difference between props and state in React, and why should state updates be immutable?"},
        {"difficulty": "Midum", "skill": "React JS", "question": "How does `useEffect` work with empty, populated, and omitted dependency arrays?"},
        {"difficulty": "Midum", "skill": "React JS", "question": "Why are stable `key` props critical when rendering dynamic lists in React?"},
        {"difficulty": "Hard", "skill": "React JS", "question": "What causes unnecessary component re-renders in React, and when should you use `React.memo`, `useMemo`, and `useCallback`?"},
        {"difficulty": "Hard", "skill": "React JS", "question": "What is a stale closure in React hooks, and how do you resolve it cleanly?"},
    ],
    "node": [
        {"difficulty": "Easy", "skill": "Node.js", "question": "How does Node.js handle concurrent I/O requests on a single-threaded event loop?"},
        {"difficulty": "Midum", "skill": "Node.js", "question": "How does Express middleware execute in sequence, and what is the role of `next()`?"},
        {"difficulty": "Hard", "skill": "Node.js", "question": "What operations block the Node.js event loop, and how do Worker Threads or child processes solve this?"},
    ],
    "angular": [
        {"difficulty": "Easy", "skill": "Angular / AngularJS", "question": "How do components, services, and dependency injection work together in Angular?"},
        {"difficulty": "Midum", "skill": "Angular / AngularJS", "question": "What is the difference between one-way binding, event binding, and two-way binding in Angular?"},
        {"difficulty": "Hard", "skill": "Angular / AngularJS", "question": "How does Angular's `OnPush` change detection strategy improve performance, and how do `switchMap` vs. `mergeMap` differ in RxJS?"},
    ],
    "vue": [
        {"difficulty": "Easy", "skill": "Vue.js", "question": "What is the difference between `computed` properties and `watch`ers in Vue.js?"},
        {"difficulty": "Midum", "skill": "Vue.js", "question": "How do props, custom events (`emit`), and Pinia/Vuex manage component communication in Vue?"},
        {"difficulty": "Hard", "skill": "Vue.js", "question": "How does Vue 3's reactivity system (`ref` and `reactive` using ES6 Proxies) track dependencies?"},
    ],
    "html_css": [
        {"difficulty": "Easy", "skill": "HTML / CSS", "question": "What is semantic HTML, and how do Flexbox and CSS Grid differ in layout use cases?"},
        {"difficulty": "Midum", "skill": "HTML / CSS", "question": "How do `relative`, `absolute`, `fixed`, and `sticky` CSS positioning behave?"},
        {"difficulty": "Hard", "skill": "HTML / CSS", "question": "How do CSS specificity, stacking contexts (`z-index`), and reflow vs. repaint affect rendering performance?"},
    ],
    "php": [
        {"difficulty": "Easy", "skill": "PHP", "question": "What is the difference between `include`, `require`, `include_once`, and `require_once` in PHP?"},
        {"difficulty": "Midum", "skill": "PHP", "question": "How do Composer autoloading (PSR-4) and namespaces structure modern PHP applications?"},
        {"difficulty": "Hard", "skill": "PHP", "question": "How do prepared statements in PDO prevent SQL injection, and how does PHP-FPM manage worker processes?"},
    ],
    "ruby": [
        {"difficulty": "Easy", "skill": "Ruby", "question": "What are symbols in Ruby, and how do blocks, Procs, and lambdas differ?"},
        {"difficulty": "Midum", "skill": "Ruby", "question": "How does MVC routing and ActiveRecord validations/callbacks work in Ruby on Rails?"},
        {"difficulty": "Hard", "skill": "Ruby", "question": "How do you identify and fix N+1 queries in Ruby on Rails ActiveRecord (`includes`, `preload`, `eager_load`)?"},
    ],
    "graphql": [
        {"difficulty": "Easy", "skill": "GraphQL", "question": "How do GraphQL queries, mutations, and schemas solve over-fetching and under-fetching compared to REST?"},
        {"difficulty": "Midum", "skill": "GraphQL", "question": "How do resolvers, input types, and GraphQL error handling work on the server?"},
        {"difficulty": "Hard", "skill": "GraphQL", "question": "What is the N+1 resolver problem in GraphQL, and how does `DataLoader` batch and cache database lookups per request?"},
    ],
    "c": [
        {"difficulty": "Easy", "skill": "C", "question": "What is the difference between stack allocation and heap allocation (`malloc`/`calloc`/`free`) in C?"},
        {"difficulty": "Midum", "skill": "C", "question": "How do pointers, pointer arithmetic, and arrays relate in C?"},
        {"difficulty": "Hard", "skill": "C", "question": "What causes segmentation faults, dangling pointers, and buffer overflows in C, and how do `volatile` and `const` affect pointer declarations?"},
    ],
    "cpp": [
        {"difficulty": "Easy", "skill": "C++", "question": "What is the difference between a pointer and a reference in C++, and when is each preferred?"},
        {"difficulty": "Midum", "skill": "C++", "question": "How do `virtual` functions, vtables, and virtual destructors enable runtime polymorphism in C++?"},
        {"difficulty": "Hard", "skill": "C++", "question": "What is RAII in C++, and how do `std::unique_ptr`, `std::shared_ptr`, and move semantics (`std::move`) manage resources?"},
    ],
    "go": [
        {"difficulty": "Easy", "skill": "Go", "question": "How do goroutines and channels work in Go, and how do unbuffered vs. buffered channels behave?"},
        {"difficulty": "Midum", "skill": "Go", "question": "How do interfaces work implicitly in Go, and why does Go prefer explicit `error` return values?"},
        {"difficulty": "Hard", "skill": "Go", "question": "How does Go's GMP scheduler multiplex goroutines onto OS threads, and how is `context.Context` used for cancellation?"},
    ],
    "rust": [
        {"difficulty": "Easy", "skill": "Rust", "question": "How do ownership, borrowing (`&T` vs. `&mut T`), and move semantics work in Rust?"},
        {"difficulty": "Midum", "skill": "Rust", "question": "How do `enum`, `match`, `Option<T>`, and `Result<T, E>` enforce exhaustive error handling in Rust?"},
        {"difficulty": "Hard", "skill": "Rust", "question": "Why are lifetime annotations needed in Rust, and how do `Arc<Mutex<T>>` and `Send`/`Sync` ensure thread safety?"},
    ],
    "swift": [
        {"difficulty": "Easy", "skill": "Swift", "question": "What is the difference between `struct` (value type) and `class` (reference type) in Swift, and how do Optionals work?"},
        {"difficulty": "Midum", "skill": "Swift", "question": "How do protocols, protocol extensions, and Swift `async/await` structure modern iOS apps?"},
        {"difficulty": "Hard", "skill": "Swift", "question": "How does Automatic Reference Counting (ARC) work in Swift, and when do you use `weak` vs. `unowned` to break retain cycles?"},
    ],
    "kotlin": [
        {"difficulty": "Easy", "skill": "Kotlin", "question": "How does Kotlin enforce null safety (`?`, `?.`, `?:`, `!!`), and what advantages do `data class` and `sealed class` provide?"},
        {"difficulty": "Midum", "skill": "Kotlin", "question": "How do scope functions (`let`, `apply`, `run`, `also`, `with`) and extension functions improve Kotlin readability?"},
        {"difficulty": "Hard", "skill": "Kotlin", "question": "How do Kotlin coroutines, `suspend` functions, and `Dispatchers` (`Main`, `IO`, `Default`) manage structured concurrency?"},
    ],
    "objc": [
        {"difficulty": "Easy", "skill": "Objective-C", "question": "How do `@interface` and `@implementation`, dynamic message sending (`[obj message]`), and `nil` messaging work in Objective-C?"},
        {"difficulty": "Midum", "skill": "Objective-C", "question": "How do categories, protocols, and blocks work in Objective-C?"},
        {"difficulty": "Hard", "skill": "Objective-C", "question": "How do property attributes (`strong`, `weak`, `copy`, `atomic`, `nonatomic`) prevent retain cycles and string mutation bugs under ARC?"},
    ],
    "r": [
        {"difficulty": "Easy", "skill": "R", "question": "What are the core data structures in R (vector, matrix, list, data.frame), and why is vectorization faster than loops?"},
        {"difficulty": "Midum", "skill": "R", "question": "How do `dplyr` pipes (`%>%` / `|>`) and `ggplot2` grammar of graphics streamline data analysis in R?"},
        {"difficulty": "Hard", "skill": "R", "question": "How does non-standard evaluation (NSE) work in `dplyr`/`tidyverse`, and how do you debug memory copies in large R data frames?"},
    ],
    "julia": [
        {"difficulty": "Easy", "skill": "Julia", "question": "What is multiple dispatch in Julia, and how does it differ from single-dispatch OOP?"},
        {"difficulty": "Midum", "skill": "Julia", "question": "How do abstract types, parametric types, and broadcasting (`.`) work in Julia?"},
        {"difficulty": "Hard", "skill": "Julia", "question": "What is type stability in Julia, and how do `@code_warntype` and JIT specialization achieve C-like performance?"},
    ],
    "matlab": [
        {"difficulty": "Easy", "skill": "MATLAB", "question": "How does matrix indexing work in MATLAB, and why does preallocating arrays improve loop performance?"},
        {"difficulty": "Midum", "skill": "MATLAB", "question": "How do cell arrays, structs, and tables differ in MATLAB?"},
        {"difficulty": "Hard", "skill": "MATLAB", "question": "How do element-wise operations (`.*`, `./`) differ from matrix algebra (`*`, `/`), and when do you use `parfor`?"},
    ],
    "sas": [
        {"difficulty": "Easy", "skill": "SAS", "question": "What is the difference between a `DATA` step and a `PROC` step in SAS, and how does the Program Data Vector (PDV) work?"},
        {"difficulty": "Midum", "skill": "SAS", "question": "How do `RETAIN`, `FIRST.`, and `LAST.` variables work during grouped `BY`-processing in SAS?"},
        {"difficulty": "Hard", "skill": "SAS", "question": "How do `MERGE` with `BY` statements vs. `PROC SQL` joins behave on many-to-many datasets in SAS?"},
    ],
    "sql": [
        {"difficulty": "Easy", "skill": "SQL", "question": "What is the difference between `INNER JOIN`, `LEFT JOIN`, and `WHERE` vs. `HAVING` in SQL?"},
        {"difficulty": "Midum", "skill": "SQL", "question": "How do `GROUP BY`, Common Table Expressions (`WITH` / CTEs), and subqueries compare for readability and performance?"},
        {"difficulty": "Hard", "skill": "SQL", "question": "How do B-tree indexes accelerate `SELECT` queries, what are ACID isolation levels, and how do window functions (`ROW_NUMBER`, `RANK`) work?"},
    ],
    "assembly": [
        {"difficulty": "Easy", "skill": "Assembly", "question": "What roles do CPU registers, the stack pointer (`RSP`/`SP`), and the instruction pointer (`RIP`/`PC`) play during function calls?"},
        {"difficulty": "Midum", "skill": "Assembly", "question": "How do addressing modes, conditional jumps, and status flags implement loops and branches in Assembly?"},
        {"difficulty": "Hard", "skill": "Assembly", "question": "How do calling conventions (e.g., System V AMD64 vs. Windows x64) pass arguments, preserve callee-saved registers, and align the stack?"},
    ],
    "zig": [
        {"difficulty": "Easy", "skill": "Zig", "question": "Why does Zig avoid hidden control flow and hidden memory allocations, and how are explicit `Allocator` parameters used?"},
        {"difficulty": "Midum", "skill": "Zig", "question": "How do error union types (`!`), `try`, `catch`, and `defer` / `errdefer` handle cleanup in Zig?"},
        {"difficulty": "Hard", "skill": "Zig", "question": "How does `comptime` in Zig replace preprocessor macros and C++ templates for compile-time generics and code generation?"},
    ],
    "nim": [
        {"difficulty": "Easy", "skill": "Nim", "question": "How does Nim combine Python-like syntax with static typing and compilation to C/C++?"},
        {"difficulty": "Midum", "skill": "Nim", "question": "How do Nim's uniform function call syntax (UFCS), `seq`, and `Option` types work?"},
        {"difficulty": "Hard", "skill": "Nim", "question": "How do Nim's AST-based macros and deterministic memory management (`ORC` / `ARC`) enable zero-cost abstractions?"},
    ],
    "crystal": [
        {"difficulty": "Easy", "skill": "Crystal", "question": "How does Crystal bring static type checking and union types (`String | Nil`) to Ruby-inspired syntax?"},
        {"difficulty": "Midum", "skill": "Crystal", "question": "How do method overloading, `struct` vs. `class`, and nil-safety checks work in Crystal?"},
        {"difficulty": "Hard", "skill": "Crystal", "question": "How do fibers and channels handle concurrency in Crystal, and how do compile-time macros avoid runtime reflection?"},
    ],
    "mojo": [
        {"difficulty": "Easy", "skill": "Mojo", "question": "How do `fn` and `def` differ in Mojo, and why does Mojo target both Python compatibility and AI hardware performance?"},
        {"difficulty": "Midum", "skill": "Mojo", "question": "How do `struct`s, compile-time `alias` parameters, and Python interop (`Python.import_module`) work in Mojo?"},
        {"difficulty": "Hard", "skill": "Mojo", "question": "How do value ownership (`owned`, `borrowed`, `inout`), SIMD vectorization, and MLIR compilation accelerate AI kernels in Mojo?"},
    ],
    "bash": [
        {"difficulty": "Easy", "skill": "Bash / Shell", "question": "What is the difference between `>` and `>>`, and how do pipes (`|`) and exit codes (`$?`) work in Bash?"},
        {"difficulty": "Midum", "skill": "Bash / Shell", "question": "How do `[[ ... ]]` test expressions, arrays, and `find` + `xargs` handle filenames with spaces?"},
        {"difficulty": "Hard", "skill": "Bash / Shell", "question": "Why should production shell scripts use `set -euo pipefail` and double-quoted variables (`\"$var\"`), and how do subshells affect variable scope?"},
    ],
    "powershell": [
        {"difficulty": "Easy", "skill": "PowerShell", "question": "How does PowerShell's object-based pipeline differ from text-based Unix shells?"},
        {"difficulty": "Midum", "skill": "PowerShell", "question": "How do `Where-Object`, `Select-Object`, `ForEach-Object`, and hashtables transform data in PowerShell?"},
        {"difficulty": "Hard", "skill": "PowerShell", "question": "How do `CmdletBinding()`, `param()` validation attributes, and `$ErrorActionPreference = 'Stop'` make PowerShell automation resilient?"},
    ],
    "groovy": [
        {"difficulty": "Easy", "skill": "Groovy", "question": "How do closures, `GString` interpolation, and dynamic vs. `@CompileStatic` typing work in Groovy?"},
        {"difficulty": "Midum", "skill": "Groovy", "question": "How do Groovy collections (`each`, `collect`, `findAll`) and safe navigation (`?.`) simplify scripting?"},
        {"difficulty": "Hard", "skill": "Groovy", "question": "How do Declarative vs. Scripted Jenkins Pipelines in Groovy manage shared libraries and CPS serialization?"},
    ],
    "lua": [
        {"difficulty": "Easy", "skill": "Lua", "question": "How do Lua tables serve as both arrays and associative dictionaries, and how does 1-based indexing affect table length (`#`)?"},
        {"difficulty": "Midum", "skill": "Lua", "question": "How do coroutines (`coroutine.create`, `resume`, `yield`) and closures work in Lua?"},
        {"difficulty": "Hard", "skill": "Lua", "question": "How do metatables (`__index`, `__newindex`) implement OOP and prototypes in Lua, and how does Lua integrate with C via the Lua stack?"},
    ],
    "perl": [
        {"difficulty": "Easy", "skill": "Perl", "question": "What are Perl's three primary variable sigils (`$`, `@`, `%`), and why are `use strict;` and `use warnings;` essential?"},
        {"difficulty": "Midum", "skill": "Perl", "question": "How do scalar vs. list context and `my` vs. `local` variable scoping behave in Perl?"},
        {"difficulty": "Hard", "skill": "Perl", "question": "How do references, nested data structures, and regular expression capture groups/lookarounds work in Perl?"},
    ],
    "haskell": [
        {"difficulty": "Easy", "skill": "Haskell", "question": "What do purity, immutability, and lazy evaluation mean in Haskell?"},
        {"difficulty": "Midum", "skill": "Haskell", "question": "How do algebraic data types, pattern matching, and typeclasses (`Eq`, `Ord`, `Show`) work in Haskell?"},
        {"difficulty": "Hard", "skill": "Haskell", "question": "How do Functor, Applicative, and Monad typeclasses sequence computations, and how can laziness cause space leaks (`foldl` vs. `foldl'`)?"},
    ],
    "elixir": [
        {"difficulty": "Easy", "skill": "Elixir", "question": "How do pattern matching, immutability, and the pipe operator (`|>`) structure data transformations in Elixir?"},
        {"difficulty": "Midum", "skill": "Elixir", "question": "How do `Enum` vs. `Stream` and `with` expressions handle multi-step workflows in Elixir?"},
        {"difficulty": "Hard", "skill": "Elixir", "question": "How do BEAM lightweight processes, message passing, and OTP Supervisors achieve fault tolerance?"},
    ],
    "erlang": [
        {"difficulty": "Easy", "skill": "Erlang", "question": "How do single-assignment variables, pattern matching, and message passing (`!` and `receive`) work in Erlang?"},
        {"difficulty": "Midum", "skill": "Erlang", "question": "How do ETS tables, tail recursion, and hot code swapping work on the BEAM VM?"},
        {"difficulty": "Hard", "skill": "Erlang", "question": "How does the 'let it crash' philosophy work with OTP Supervisors, `GenServer`, and process links/monitors in Erlang?"},
    ],
    "scala": [
        {"difficulty": "Easy", "skill": "Scala", "question": "What is the difference between `val`, `var`, `def`, and `case class` in Scala?"},
        {"difficulty": "Midum", "skill": "Scala", "question": "How do traits, sealed traits, and pattern matching model domain states safely in Scala?"},
        {"difficulty": "Hard", "skill": "Scala", "question": "How do `Option`, `Either`, `Future`, and implicit/given conversions work in functional Scala and Apache Spark pipelines?"},
    ],
    "clojure": [
        {"difficulty": "Easy", "skill": "Clojure", "question": "How do persistent immutable data structures (vectors, maps, sets) and Lisp S-expressions work in Clojure?"},
        {"difficulty": "Midum", "skill": "Clojure", "question": "How do lazy sequences (`map`, `filter`, `reduce`) and threading macros (`->`, `->>`) work in Clojure?"},
        {"difficulty": "Hard", "skill": "Clojure", "question": "How do `atom`, `ref` (Software Transactional Memory), and `agent` manage state safely across threads in Clojure?"},
    ],
    "fsharp": [
        {"difficulty": "Easy", "skill": "F#", "question": "How do discriminated unions, records, and exhaustive pattern matching eliminate null reference bugs in F#?"},
        {"difficulty": "Midum", "skill": "F#", "question": "How do pipe operators (`|>`), `Option`, and `Result` types structure railway-oriented programming in F#?"},
        {"difficulty": "Hard", "skill": "F#", "question": "How do computation expressions (`async { }`, `result { }`) and tail recursion work in F# on the .NET CLR?"},
    ],
    "ocaml": [
        {"difficulty": "Easy", "skill": "OCaml", "question": "How do Hindley-Milner type inference, algebraic data types, and pattern matching work in OCaml?"},
        {"difficulty": "Midum", "skill": "OCaml", "question": "How do signatures (`.mli` files), modules, and `option`/`result` types enforce encapsulation in OCaml?"},
        {"difficulty": "Hard", "skill": "OCaml", "question": "How do functors (parameterized modules) and tail-recursive functions structure large modular systems in OCaml?"},
    ],
    "lisp": [
        {"difficulty": "Easy", "skill": "Common Lisp / Scheme", "question": "What does homoiconicity ('code as data') mean in Lisp, and how do `car`, `cdr`, and `cons` manipulate lists?"},
        {"difficulty": "Midum", "skill": "Common Lisp / Scheme", "question": "How do lexical vs. dynamic scoping and higher-order functions work in Common Lisp / Scheme?"},
        {"difficulty": "Hard", "skill": "Common Lisp / Scheme", "question": "How do Lisp macros (`defmacro` / `syntax-rules`) differ from functions, and how do you avoid variable capture (hygienic macros / `gensym`)?"},
    ],
    "prolog": [
        {"difficulty": "Easy", "skill": "Prolog", "question": "How do facts, rules, unification, and backtracking answer queries in Prolog?"},
        {"difficulty": "Midum", "skill": "Prolog", "question": "How does recursion over lists (`[Head|Tail]`) and accumulator passing work in Prolog?"},
        {"difficulty": "Hard", "skill": "Prolog", "question": "How does the cut operator (`!`) control backtracking in Prolog, and what is the difference between green cuts and red cuts?"},
    ],
    "dart": [
        {"difficulty": "Easy", "skill": "Dart / Flutter", "question": "How does Dart's sound null safety work, and what is the difference between `final` and `const`?"},
        {"difficulty": "Midum", "skill": "Dart / Flutter", "question": "How do StatelessWidget, StatefulWidget, and the Widget/Element/RenderObject trees work in Flutter?"},
        {"difficulty": "Hard", "skill": "Dart / Flutter", "question": "How does Dart's single-threaded event loop handle `Future` and `Stream`, and when do you use Isolates in Flutter?"},
    ],
    "solidity": [
        {"difficulty": "Easy", "skill": "Solidity", "question": "What are the differences between `storage`, `memory`, and `calldata` data locations in Solidity, and how do they affect gas costs?"},
        {"difficulty": "Midum", "skill": "Solidity", "question": "How do `external`, `public`, `internal`, and `private` visibility modifiers and custom errors work in Solidity?"},
        {"difficulty": "Hard", "skill": "Solidity", "question": "How do reentrancy attacks work on Ethereum smart contracts, and how do the Checks-Effects-Interactions pattern and `ReentrancyGuard` prevent them?"},
    ],
    "vyper": [
        {"difficulty": "Easy", "skill": "Vyper", "question": "How does Vyper differ from Solidity in design philosophy (no inheritance, no function overloading, built-in bounds checking)?"},
        {"difficulty": "Midum", "skill": "Vyper", "question": "How do fixed-size arrays (`DynArray`), events, and interfaces work in Vyper?"},
        {"difficulty": "Hard", "skill": "Vyper", "question": "How do `@nonreentrant`, `@external`, and `@view` decorators enforce smart contract security on the EVM in Vyper?"},
    ],
    "move": [
        {"difficulty": "Easy", "skill": "Move", "question": "How does Move treat digital assets as linear resources that cannot be copied or implicitly discarded?"},
        {"difficulty": "Midum", "skill": "Move", "question": "How do modules, `signer` references, and global storage operators (`move_to`, `borrow_global`) work in Move?"},
        {"difficulty": "Hard", "skill": "Move", "question": "How do struct abilities (`copy`, `drop`, `store`, `key`) and Move's bytecode verifier prevent double-spending and reentrancy?"},
    ],
    "cobol": [
        {"difficulty": "Easy", "skill": "COBOL", "question": "What are the four divisions of a COBOL program (Identification, Environment, Data, Procedure) and their purpose?"},
        {"difficulty": "Midum", "skill": "COBOL", "question": "How do `PIC` clauses, `PERFORM` loops, and `EVALUATE` statements structure COBOL business logic?"},
        {"difficulty": "Hard", "skill": "COBOL", "question": "How do `COMP` and `COMP-3` (packed decimal) storage formats work in COBOL, and how do VSAM files handle indexed access?"},
    ],
    "abap": [
        {"difficulty": "Easy", "skill": "SAP ABAP", "question": "What is the difference between transparent tables, pooled tables, and cluster tables in the SAP ABAP Dictionary?"},
        {"difficulty": "Midum", "skill": "SAP ABAP", "question": "How do internal tables (`STANDARD`, `SORTED`, `HASHED`), `LOOP AT`, and field-symbols work in ABAP?"},
        {"difficulty": "Hard", "skill": "SAP ABAP", "question": "How do you optimize slow ABAP `SELECT` statements on SAP HANA (avoiding `SELECT *`, `FOR ALL ENTRIES`, and using CDS views)?"},
    ],
    "fortran": [
        {"difficulty": "Easy", "skill": "Fortran", "question": "How does column-major array ordering in Fortran affect loop nesting and cache performance?"},
        {"difficulty": "Midum", "skill": "Fortran", "question": "How do `module`s, `implicit none`, and whole-array operations simplify numerical Fortran code?"},
        {"difficulty": "Hard", "skill": "Fortran", "question": "How do `intent(in)`, `intent(out)`, `intent(inout)`, and OpenMP/MPI directives enable safe parallel scientific computing in Fortran?"},
    ],
    "delphi": [
        {"difficulty": "Easy", "skill": "Delphi / Pascal", "question": "How does Delphi manage object lifetimes (`Create` / `Free` / `try...finally`) compared to reference-counted interfaces?"},
        {"difficulty": "Midum", "skill": "Delphi / Pascal", "question": "How do properties, events (`TNotifyEvent`), and generic collections (`TList<T>`) work in Delphi?"},
        {"difficulty": "Hard", "skill": "Delphi / Pascal", "question": "How do VCL/FMX message loops and `TThread.Synchronize` / `TThread.Queue` safely update UI controls from background threads?"},
    ],
    "vbnet": [
        {"difficulty": "Easy", "skill": "VB.NET", "question": "What are the differences between `ByVal` and `ByRef`, and why is `Option Strict On` recommended in VB.NET?"},
        {"difficulty": "Midum", "skill": "VB.NET", "question": "How do `Module` vs. `Class`, `Shared` members, and `Try...Catch...Finally` work in VB.NET?"},
        {"difficulty": "Hard", "skill": "VB.NET", "question": "How do `Async`/`Await`, LINQ deferred execution, and `Using` blocks (`IDisposable`) prevent resource leaks in VB.NET?"},
    ],
}


def _build_extended_skill_questions(skill_label: str) -> List[Dict[str, str]]:
    """Provides additional unique Easy, Midum, and Hard questions per detected skill
    so repeated clicks on 'More Questions' keep revealing non-repeating items."""
    return [
        {
            "difficulty": "Easy",
            "skill": skill_label,
            "question": f"What are the core building blocks and standard conventions of {skill_label} that every developer should know?",
        },
        {
            "difficulty": "Easy",
            "skill": skill_label,
            "question": f"Which built-in tools, package managers, or libraries do you rely on most when starting a {skill_label} project?",
        },
        {
            "difficulty": "Midum",
            "skill": skill_label,
            "question": f"How do you structure error handling, logging, and automated unit tests in a {skill_label} codebase?",
        },
        {
            "difficulty": "Midum",
            "skill": skill_label,
            "question": f"What are the most common bugs or anti-patterns you encounter in {skill_label}, and how do you prevent them during code reviews?",
        },
        {
            "difficulty": "Hard",
            "skill": skill_label,
            "question": f"How do you profile, diagnose performance bottlenecks, and scale a high-throughput {skill_label} service in production?",
        },
        {
            "difficulty": "Hard",
            "skill": skill_label,
            "question": f"Describe a complex architectural or concurrency trade-off you solved in {skill_label} and how you validated the fix.",
        },
    ]


def generate_jd_questions(job_description: str) -> List[Dict[str, str]]:
    text = job_description or ""
    matched_entries = []

    for key, label, patterns in SKILL_PATTERNS:
        if any(re.search(pat, text, flags=re.IGNORECASE) for pat in patterns):
            matched_entries.append((key, label))

    if not matched_entries:
        matched_entries = [("python", "Python"), ("sql", "SQL")]

    easy_pools: List[List[Dict[str, str]]] = []
    midum_pools: List[List[Dict[str, str]]] = []
    hard_pools: List[List[Dict[str, str]]] = []
    seen_questions: set[str] = set()

    for key, label in matched_entries:
        skill_easy: List[Dict[str, str]] = []
        skill_midum: List[Dict[str, str]] = []
        skill_hard: List[Dict[str, str]] = []

        combined_source = list(QUESTION_BANK.get(key, [])) + _build_extended_skill_questions(label)

        for item in combined_source:
            q_text = str(item.get("question") or "").strip()
            if not q_text:
                continue
            dedupe_key = q_text.lower()
            if dedupe_key in seen_questions:
                continue
            seen_questions.add(dedupe_key)

            diff_raw = str(item.get("difficulty") or "").strip().lower()
            skill_name = str(item.get("skill") or label).strip() or label

            if diff_raw in {"hard", "advanced"}:
                skill_hard.append({"difficulty": "Hard", "skill": skill_name, "question": q_text})
            elif diff_raw in {"midum", "medium", "intermediate"}:
                skill_midum.append({"difficulty": "Midum", "skill": skill_name, "question": q_text})
            else:
                skill_easy.append({"difficulty": "Easy", "skill": skill_name, "question": q_text})

        easy_pools.append(skill_easy)
        midum_pools.append(skill_midum)
        hard_pools.append(skill_hard)

    # Round-robin across all detected JD skills for Easy, then Midum, then Hard
    ordered: List[Dict[str, str]] = []
    for pools in (easy_pools, midum_pools, hard_pools):
        idx = 0
        while True:
            added = False
            for pool in pools:
                if idx < len(pool):
                    ordered.append(pool[idx])
                    added = True
            if not added:
                break
            idx += 1

    return ordered