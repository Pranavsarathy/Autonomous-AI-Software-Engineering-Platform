from __future__ import annotations

import ast
import hashlib
import re
from collections import defaultdict
from pathlib import Path
from app.schemas import (
    CodeFindingOut,
    FindingCategory,
    LanguageCoverageOut,
    RepoFileInput,
    Severity,
    SourceType,
    SymbolOut,
)

EXTENSION_LANGUAGE_MAP = {
    ".py": "Python",
    ".java": "Java",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".go": "Go",
    ".rs": "Rust",
    ".c": "C",
    ".h": "C",
    ".cpp": "C++",
    ".cc": "C++",
    ".hpp": "C++",
    ".sql": "SQL",
    ".json": "JSON",
    ".yml": "YAML",
    ".yaml": "YAML",
    ".md": "Markdown",
}

AST_LANGUAGES = {"Python", "Java", "TypeScript", "JavaScript", "Go", "Rust", "C", "C++"}
COMPLEXITY_LANGUAGES = {"Python", "Java", "TypeScript", "JavaScript", "Go", "Rust", "C", "C++"}
SECURITY_LANGUAGES = {"Python", "Java", "TypeScript", "JavaScript", "Go", "Rust", "C", "C++", "YAML", "JSON"}


def detect_language(path: str, explicit: str | None = None) -> str:
    if explicit:
        return explicit
    ext = Path(path).suffix.lower()
    if Path(path).name == "Dockerfile":
        return "Docker"
    return EXTENSION_LANGUAGE_MAP.get(ext, "Other")


def detect_frameworks(files: list[RepoFileInput]) -> list[str]:
    frameworks: set[str] = set()
    for f in files:
        name = Path(f.path).name.lower()
        content = f.content
        if name == "package.json":
            if '"react"' in content:
                frameworks.add("React")
            if '"next"' in content:
                frameworks.add("Next.js")
            if '"vite"' in content:
                frameworks.add("Vite")
            if '"express"' in content:
                frameworks.add("Express")
            if '"vitest"' in content:
                frameworks.add("Vitest")
            if '"jest"' in content:
                frameworks.add("Jest")
            if '"@playwright/test"' in content:
                frameworks.add("Playwright")
        elif name == "pom.xml" or name.endswith(".gradle"):
            if "spring-boot" in content:
                frameworks.add("Spring Boot")
            if "junit" in content:
                frameworks.add("JUnit 5")
        elif name in ("requirements.txt", "pyproject.toml"):
            low = content.lower()
            if "fastapi" in low:
                frameworks.add("FastAPI")
            if "django" in low:
                frameworks.add("Django")
            if "flask" in low:
                frameworks.add("Flask")
            if "langgraph" in low:
                frameworks.add("LangGraph")
            if "pytest" in low:
                frameworks.add("Pytest")
        elif "from fastapi" in content or "FastAPI(" in content:
            frameworks.add("FastAPI")
        elif "@SpringBootApplication" in content or "@RestController" in content:
            frameworks.add("Spring Boot")
    return sorted(frameworks)


def _python_cyclomatic_complexity(node: ast.AST) -> int:
    complexity = 1
    for child in ast.walk(node):
        if isinstance(child, (ast.If, ast.While, ast.For, ast.AsyncFor, ast.ExceptHandler, ast.With, ast.AsyncWith, ast.IfExp)):
            complexity += 1
        elif isinstance(child, ast.BoolOp):
            complexity += max(1, len(child.values) - 1)
    return complexity


def _analyze_python_file(file: RepoFileInput) -> tuple[list[SymbolOut], list[CodeFindingOut], list[str], dict[str, list[str]]]:
    symbols: list[SymbolOut] = []
    findings: list[CodeFindingOut] = []
    imports: list[str] = []
    calls: dict[str, list[str]] = defaultdict(list)

    try:
        tree = ast.parse(file.content)
    except SyntaxError as exc:
        findings.append(
            CodeFindingOut(
                category=FindingCategory.BUG,
                source_type=SourceType.DETERMINISTIC,
                severity=Severity.HIGH,
                title="Python Syntax Error",
                description=f"SyntaxError: {exc.msg}",
                file_path=file.path,
                start_line=exc.lineno or 1,
                end_line=exc.lineno or 1,
                evidence_snippet=exc.text.strip() if exc.text else "",
                suggested_fix="Fix the syntax error so the module can be parsed and executed.",
            )
        )
        return symbols, findings, imports, calls

    lines = file.content.splitlines()

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.append(alias.name)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.append(node.module)
        elif isinstance(node, ast.ClassDef):
            end_line = getattr(node, "end_lineno", node.lineno) or node.lineno
            symbols.append(
                SymbolOut(
                    name=node.name,
                    symbol_type="CLASS",
                    file_path=file.path,
                    start_line=node.lineno,
                    end_line=end_line,
                    complexity=_python_cyclomatic_complexity(node),
                )
            )
            if not re.match(r"^[A-Z][A-Za-z0-9]*$", node.name):
                findings.append(
                    CodeFindingOut(
                        category=FindingCategory.SMELL,
                        source_type=SourceType.DETERMINISTIC,
                        severity=Severity.LOW,
                        title="Class Naming Convention Violation",
                        description=f"Class '{node.name}' should follow PascalCase naming.",
                        file_path=file.path,
                        start_line=node.lineno,
                        end_line=node.lineno,
                        evidence_snippet=lines[node.lineno - 1] if node.lineno <= len(lines) else "",
                        suggested_fix=f"Rename '{node.name}' to PascalCase.",
                    )
                )
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            end_line = getattr(node, "end_lineno", node.lineno) or node.lineno
            comp = _python_cyclomatic_complexity(node)
            symbols.append(
                SymbolOut(
                    name=node.name,
                    symbol_type="FUNCTION",
                    file_path=file.path,
                    start_line=node.lineno,
                    end_line=end_line,
                    complexity=comp,
                )
            )
            # Call graph edges inside function
            for sub in ast.walk(node):
                if isinstance(sub, ast.Call):
                    if isinstance(sub.func, ast.Name):
                        calls[node.name].append(sub.func.id)
                    elif isinstance(sub.func, ast.Attribute):
                        calls[node.name].append(sub.func.attr)

            # High cyclomatic complexity
            if comp >= 10:
                findings.append(
                    CodeFindingOut(
                        category=FindingCategory.PERFORMANCE,
                        source_type=SourceType.DETERMINISTIC,
                        severity=Severity.MEDIUM if comp < 15 else Severity.HIGH,
                        title=f"High Cyclomatic Complexity ({comp})",
                        description=f"Function '{node.name}' has cyclomatic complexity {comp}, making it harder to test and maintain.",
                        file_path=file.path,
                        start_line=node.lineno,
                        end_line=end_line,
                        evidence_snippet=lines[node.lineno - 1] if node.lineno <= len(lines) else "",
                        suggested_fix="Extract nested branches into smaller, single-purpose helper functions.",
                    )
                )

            # Mutable default arguments
            for default in node.args.defaults:
                if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                    findings.append(
                        CodeFindingOut(
                            category=FindingCategory.BUG,
                            source_type=SourceType.DETERMINISTIC,
                            severity=Severity.MEDIUM,
                            title="Mutable Default Argument",
                            description=f"Function '{node.name}' uses a mutable default argument, which is shared across calls.",
                            file_path=file.path,
                            start_line=node.lineno,
                            end_line=node.lineno,
                            evidence_snippet=lines[node.lineno - 1] if node.lineno <= len(lines) else "",
                            suggested_fix="Use None as default and initialize inside the function body.",
                        )
                    )

            # Dead code after return/raise
            for idx, stmt in enumerate(node.body[:-1]):
                if isinstance(stmt, (ast.Return, ast.Raise)):
                    dead_stmt = node.body[idx + 1]
                    findings.append(
                        CodeFindingOut(
                            category=FindingCategory.DEAD_CODE,
                            source_type=SourceType.DETERMINISTIC,
                            severity=Severity.MEDIUM,
                            title="Unreachable Dead Code",
                            description=f"Statement in '{node.name}' appears after an unconditional return/raise.",
                            file_path=file.path,
                            start_line=dead_stmt.lineno,
                            end_line=getattr(dead_stmt, "end_lineno", dead_stmt.lineno) or dead_stmt.lineno,
                            evidence_snippet=lines[dead_stmt.lineno - 1] if dead_stmt.lineno <= len(lines) else "",
                            suggested_fix="Remove unreachable code or fix control flow.",
                        )
                    )
                    break

            # Unused local variables (simple deterministic check)
            assigned: dict[str, int] = {}
            loaded: set[str] = set()
            for sub in ast.walk(node):
                if isinstance(sub, ast.Name):
                    if isinstance(sub.ctx, ast.Store) and not sub.id.startswith("_"):
                        assigned.setdefault(sub.id, sub.lineno)
                    elif isinstance(sub.ctx, ast.Load):
                        loaded.add(sub.id)
            for var_name, ln in assigned.items():
                if var_name not in loaded:
                    findings.append(
                        CodeFindingOut(
                            category=FindingCategory.DEAD_CODE,
                            source_type=SourceType.DETERMINISTIC,
                            severity=Severity.LOW,
                            title=f"Unused Variable '{var_name}'",
                            description=f"Local variable '{var_name}' is assigned in '{node.name}' but never read.",
                            file_path=file.path,
                            start_line=ln,
                            end_line=ln,
                            evidence_snippet=lines[ln - 1] if ln <= len(lines) else "",
                            suggested_fix=f"Remove '{var_name}' or prefix with '_' if intentionally unused.",
                        )
                    )

        elif isinstance(node, ast.ExceptHandler) and node.type is None:
            findings.append(
                CodeFindingOut(
                    category=FindingCategory.SMELL,
                    source_type=SourceType.DETERMINISTIC,
                    severity=Severity.MEDIUM,
                    title="Bare Except Clause",
                    description="Bare 'except:' catches SystemExit and KeyboardInterrupt, masking unexpected errors.",
                    file_path=file.path,
                    start_line=node.lineno,
                    end_line=node.lineno,
                    evidence_snippet=lines[node.lineno - 1] if node.lineno <= len(lines) else "",
                    suggested_fix="Catch a specific exception type such as 'except Exception as exc:'.",
                )
            )

    return symbols, findings, sorted(set(imports)), {k: sorted(set(v)) for k, v in calls.items()}


GENERIC_FUNC_PATTERNS = {
    "Java": re.compile(r"(?:public|private|protected|static|\s)+[\w<>\[\]]+\s+(\w+)\s*\([^)]*\)\s*(?:throws\s+[\w,\s]+)?\{"),
    "TypeScript": re.compile(r"(?:export\s+)?(?:async\s+)?function\s+(\w+)\s*\(|(?:const|let)\s+(\w+)\s*=\s*(?:async\s+)?\([^)]*\)\s*=>"),
    "JavaScript": re.compile(r"(?:export\s+)?(?:async\s+)?function\s+(\w+)\s*\(|(?:const|let)\s+(\w+)\s*=\s*(?:async\s+)?\([^)]*\)\s*=>"),
    "Go": re.compile(r"^func\s+(?:\([^)]+\)\s+)?(\w+)\s*\(", re.MULTILINE),
    "Rust": re.compile(r"(?:pub\s+)?(?:async\s+)?fn\s+(\w+)\s*\("),
    "C": re.compile(r"^\s*[\w\*\s]+\s+(\w+)\s*\([^;]*\)\s*\{", re.MULTILINE),
    "C++": re.compile(r"^\s*[\w\*:<>\s]+\s+(\w+)\s*\([^;]*\)\s*\{", re.MULTILINE),
}

CLASS_PATTERNS = re.compile(r"\b(?:class|interface|struct|enum)\s+(\w+)")
IMPORT_PATTERN = re.compile(r"^\s*(?:import|from|#include|use)\s+([^\s;\"']+)", re.MULTILINE)


def _analyze_generic_file(file: RepoFileInput, lang: str) -> tuple[list[SymbolOut], list[CodeFindingOut], list[str]]:
    symbols: list[SymbolOut] = []
    findings: list[CodeFindingOut] = []
    imports = [m.group(1) for m in IMPORT_PATTERN.finditer(file.content)]
    lines = file.content.splitlines()

    for idx, line in enumerate(lines, start=1):
        cm = CLASS_PATTERNS.search(line)
        if cm:
            symbols.append(
                SymbolOut(
                    name=cm.group(1),
                    symbol_type="CLASS",
                    file_path=file.path,
                    start_line=idx,
                    end_line=min(len(lines), idx + 20),
                    complexity=1,
                )
            )

    pat = GENERIC_FUNC_PATTERNS.get(lang)
    if pat:
        for m in pat.finditer(file.content):
            name = next((g for g in m.groups() if g), None)
            if not name or name in ("if", "for", "while", "switch", "catch"):
                continue
            line_no = file.content[: m.start()].count("\n") + 1
            branch_count = 1 + len(re.findall(r"\b(if|else if|for|while|case|catch|\?\s*:)\b", file.content[m.start() : m.start() + 1200]))
            symbols.append(
                SymbolOut(
                    name=name,
                    symbol_type="FUNCTION",
                    file_path=file.path,
                    start_line=line_no,
                    end_line=min(len(lines), line_no + 15),
                    complexity=branch_count,
                )
            )
            if branch_count >= 10:
                findings.append(
                    CodeFindingOut(
                        category=FindingCategory.PERFORMANCE,
                        source_type=SourceType.DETERMINISTIC,
                        severity=Severity.MEDIUM,
                        title=f"High Branch Complexity in '{name}' ({branch_count})",
                        description=f"Function '{name}' contains {branch_count} decision branches.",
                        file_path=file.path,
                        start_line=line_no,
                        end_line=line_no,
                        evidence_snippet=lines[line_no - 1] if line_no <= len(lines) else "",
                        suggested_fix="Split complex conditional logic into smaller functions.",
                    )
                )

    # Generic TODO/FIXME/empty catch smell
    for idx, line in enumerate(lines, start=1):
        if "TODO" in line or "FIXME" in line:
            findings.append(
                CodeFindingOut(
                    category=FindingCategory.SMELL,
                    source_type=SourceType.DETERMINISTIC,
                    severity=Severity.INFO,
                    title="Unresolved TODO/FIXME Marker",
                    description="Code contains an unresolved technical debt marker.",
                    file_path=file.path,
                    start_line=idx,
                    end_line=idx,
                    evidence_snippet=line.strip(),
                    suggested_fix="Address the pending item or convert it into a tracked issue.",
                )
            )

    return symbols, findings, sorted(set(imports))


def _detect_duplicate_blocks(files: list[RepoFileInput]) -> list[CodeFindingOut]:
    """Deterministic 6-line sliding window duplicate code detector."""
    seen: dict[str, tuple[str, int]] = {}
    findings: list[CodeFindingOut] = []
    reported: set[tuple[str, str]] = set()

    for f in files:
        lines = [ln.strip() for ln in f.content.splitlines()]
        if len(lines) < 6:
            continue
        for i in range(len(lines) - 5):
            block = "\n".join(lines[i : i + 6])
            if len(block) < 80:
                continue
            digest = hashlib.sha256(block.encode("utf-8")).hexdigest()
            if digest in seen:
                orig_path, orig_line = seen[digest]
                if orig_path != f.path and (orig_path, f.path) not in reported:
                    reported.add((orig_path, f.path))
                    findings.append(
                        CodeFindingOut(
                            category=FindingCategory.DUPLICATE,
                            source_type=SourceType.DETERMINISTIC,
                            severity=Severity.LOW,
                            title="Duplicate Code Block Detected",
                            description=f"6+ identical lines found in '{f.path}' (L{i+1}) and '{orig_path}' (L{orig_line}).",
                            file_path=f.path,
                            start_line=i + 1,
                            end_line=i + 6,
                            evidence_snippet=lines[i],
                            suggested_fix="Extract shared logic into a reusable helper or module.",
                        )
                    )
            else:
                seen[digest] = (f.path, i + 1)
    return findings


def analyze_codebase(files: list[RepoFileInput]) -> dict:
    languages: dict[str, int] = defaultdict(int)
    all_symbols: list[SymbolOut] = []
    all_findings: list[CodeFindingOut] = []
    dependency_graph: dict[str, list[str]] = {}
    call_graph: dict[str, list[str]] = {}

    for f in files:
        lang = detect_language(f.path, f.language)
        languages[lang] += 1
        if lang == "Python":
            syms, finds, imps, calls = _analyze_python_file(f)
            all_symbols.extend(syms)
            all_findings.extend(finds)
            dependency_graph[f.path] = imps
            for fn, targets in calls.items():
                call_graph[f"{f.path}::{fn}"] = targets
        elif lang in AST_LANGUAGES:
            syms, finds, imps = _analyze_generic_file(f, lang)
            all_symbols.extend(syms)
            all_findings.extend(finds)
            dependency_graph[f.path] = imps

    all_findings.extend(_detect_duplicate_blocks(files))

    coverage = [
        LanguageCoverageOut(
            language=lang,
            file_count=count,
            ast_supported=lang in AST_LANGUAGES,
            complexity_supported=lang in COMPLEXITY_LANGUAGES,
            security_supported=lang in SECURITY_LANGUAGES,
        )
        for lang, count in sorted(languages.items(), key=lambda kv: -kv[1])
    ]

    primary_language = next((l for l, _ in sorted(languages.items(), key=lambda kv: -kv[1]) if l != "Other"), None)
    frameworks = detect_frameworks(files)

    return {
        "primary_language": primary_language,
        "languages": dict(languages),
        "frameworks": frameworks,
        "language_coverage": coverage,
        "symbols": all_symbols,
        "dependency_graph": dependency_graph,
        "call_graph": call_graph,
        "findings": all_findings,
    }
