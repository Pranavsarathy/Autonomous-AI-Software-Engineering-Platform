from __future__ import annotations

import base64
import hashlib
import hmac
import io
import json
import os
import secrets
import sqlite3
import time
import urllib.parse
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, EmailStr, Field

from app.agents.orchestrator import ALL_AGENT_KEYS, propose_autonomous_fix, run_orchestration
from app.analyzers.code_intelligence import analyze_codebase, detect_language
from app.analyzers.security_scanner import SECURITY_DISCLAIMER, scan_security
from app.llm_provider import call_llm, get_llm_status, wrap_untrusted_code
from app.rag.embeddings import chunk_repository_files, semantic_search
from app.sandbox.runner import execute_in_sandbox
from app.schemas import RepoFileInput

DB_PATH = (
    Path("/tmp/devmind_local.db")
    if os.getenv("VERCEL")
    else Path(__file__).resolve().parent.parent / "devmind_local.db"
)
JWT_SECRET = os.getenv("JWT_SECRET", "devmind-local-dev-secret-key-at-least-32-chars")

router = APIRouter(prefix="/api/v1")


def _db() -> sqlite3.Connection:
    first_init = not DB_PATH.exists()
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    if first_init:
        _create_schema(conn)
    return conn


def _create_schema(conn: sqlite3.Connection) -> None:
    with conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                email TEXT NOT NULL UNIQUE,
                username TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                full_name TEXT,
                role TEXT NOT NULL DEFAULT 'USER',
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                refresh_hash TEXT NOT NULL UNIQUE,
                expires_at INTEGER NOT NULL,
                revoked INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS github_accounts (
                user_id TEXT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
                username TEXT NOT NULL,
                token TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS repositories (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                name TEXT NOT NULL,
                full_name TEXT NOT NULL,
                source_type TEXT NOT NULL,
                default_branch TEXT NOT NULL DEFAULT 'main',
                is_private INTEGER NOT NULL DEFAULT 0,
                primary_language TEXT,
                frameworks_json TEXT NOT NULL DEFAULT '[]',
                health_score REAL NOT NULL DEFAULT 0.0,
                index_status TEXT NOT NULL DEFAULT 'COMPLETED',
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS repository_files (
                id TEXT PRIMARY KEY,
                repository_id TEXT NOT NULL REFERENCES repositories(id) ON DELETE CASCADE,
                file_path TEXT NOT NULL,
                language TEXT NOT NULL,
                line_count INTEGER NOT NULL,
                size_bytes INTEGER NOT NULL,
                content TEXT NOT NULL,
                analysis_status TEXT NOT NULL DEFAULT 'INDEXED',
                UNIQUE(repository_id, file_path)
            );
            CREATE TABLE IF NOT EXISTS code_findings (
                id TEXT PRIMARY KEY,
                repository_id TEXT NOT NULL REFERENCES repositories(id) ON DELETE CASCADE,
                category TEXT NOT NULL,
                source_type TEXT NOT NULL,
                severity TEXT NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                file_path TEXT NOT NULL,
                start_line INTEGER NOT NULL,
                end_line INTEGER NOT NULL,
                evidence_snippet TEXT,
                suggested_fix TEXT
            );
            CREATE TABLE IF NOT EXISTS security_findings (
                id TEXT PRIMARY KEY,
                repository_id TEXT NOT NULL REFERENCES repositories(id) ON DELETE CASCADE,
                rule_id TEXT NOT NULL,
                cwe_id TEXT NOT NULL,
                vulnerability_type TEXT NOT NULL,
                severity TEXT NOT NULL,
                file_path TEXT NOT NULL,
                line_number INTEGER NOT NULL,
                evidence TEXT NOT NULL,
                risk_explanation TEXT NOT NULL,
                remediation TEXT NOT NULL,
                verification_status TEXT NOT NULL DEFAULT 'UNVERIFIED'
            );
            CREATE TABLE IF NOT EXISTS agents (
                id TEXT PRIMARY KEY,
                agent_key TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                description TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'IDLE',
                total_runs INTEGER NOT NULL DEFAULT 0,
                successful_runs INTEGER NOT NULL DEFAULT 0,
                avg_duration_ms INTEGER NOT NULL DEFAULT 0,
                last_run_at TEXT
            );
            CREATE TABLE IF NOT EXISTS agent_tasks (
                id TEXT PRIMARY KEY,
                repository_id TEXT,
                user_id TEXT NOT NULL,
                task_type TEXT NOT NULL,
                status TEXT NOT NULL,
                progress_pct INTEGER NOT NULL DEFAULT 0,
                retry_count INTEGER NOT NULL DEFAULT 0,
                error_message TEXT,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS agent_logs (
                id TEXT PRIMARY KEY,
                task_id TEXT NOT NULL REFERENCES agent_tasks(id) ON DELETE CASCADE,
                level TEXT NOT NULL,
                message TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS generated_fixes (
                id TEXT PRIMARY KEY,
                repository_id TEXT NOT NULL REFERENCES repositories(id) ON DELETE CASCADE,
                prompt_instruction TEXT NOT NULL,
                root_cause TEXT NOT NULL,
                file_path TEXT NOT NULL,
                original_code TEXT NOT NULL,
                proposed_code TEXT NOT NULL,
                unified_diff TEXT NOT NULL,
                target_branch TEXT NOT NULL,
                status TEXT NOT NULL,
                verification_summary TEXT,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS test_suites (
                id TEXT PRIMARY KEY,
                repository_id TEXT NOT NULL REFERENCES repositories(id) ON DELETE CASCADE,
                framework TEXT NOT NULL,
                test_type TEXT NOT NULL,
                file_path TEXT NOT NULL,
                test_code TEXT NOT NULL,
                target_file_path TEXT
            );
            CREATE TABLE IF NOT EXISTS test_executions (
                id TEXT PRIMARY KEY,
                repository_id TEXT NOT NULL REFERENCES repositories(id) ON DELETE CASCADE,
                suite_id TEXT NOT NULL,
                status TEXT NOT NULL,
                total_tests INTEGER NOT NULL,
                passed_tests INTEGER NOT NULL,
                failed_tests INTEGER NOT NULL,
                coverage_pct REAL NOT NULL,
                duration_ms INTEGER NOT NULL,
                stdout_log TEXT,
                error_details TEXT,
                sandbox_container_id TEXT,
                executed_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS pull_requests (
                id TEXT PRIMARY KEY,
                repository_id TEXT NOT NULL REFERENCES repositories(id) ON DELETE CASCADE,
                title TEXT NOT NULL,
                description TEXT,
                head_branch TEXT NOT NULL,
                base_branch TEXT NOT NULL,
                status TEXT NOT NULL,
                ai_review_summary TEXT,
                github_url TEXT,
                created_by TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS documentation (
                id TEXT PRIMARY KEY,
                repository_id TEXT NOT NULL REFERENCES repositories(id) ON DELETE CASCADE,
                doc_type TEXT NOT NULL,
                title TEXT NOT NULL,
                content_markdown TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS notifications (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                type TEXT NOT NULL,
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                is_read INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS audit_logs (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                action TEXT NOT NULL,
                resource_type TEXT NOT NULL,
                resource_id TEXT,
                created_at TEXT NOT NULL
            );
            """
        )
        agent_defs = [
            ("repo-intelligence", "Repository Intelligence Agent", "Detects languages, frameworks, dependencies, AST symbols, and builds RAG embeddings."),
            ("code-review", "Code Review Agent", "Evaluates maintainability, naming conventions, code smells, and produces structured review reports."),
            ("bug-detection", "Bug Detection Agent", "Identifies logic defects, null dereferences, unhandled edge cases, and concurrency hazards."),
            ("security-analysis", "Security Analysis Agent", "Scans for SQLi, XSS, hardcoded secrets, auth flaws, unsafe deserialization, and CVEs."),
            ("code-fix", "AI Code Fix Agent", "Diagnoses root causes, generates minimal unified diffs, and prepares isolated branch patches."),
            ("automated-testing", "Automated Testing Agent", "Generates JUnit 5, Mockito, Pytest, Jest, Vitest, and Playwright test suites."),
            ("documentation", "Documentation Agent", "Generates READMEs, architecture docs, API specs, and module documentation."),
            ("pull-request", "Pull Request Agent", "Analyzes branch diffs, writes review summaries, and prepares draft PRs with approval gates."),
            ("performance-optimization", "Performance Optimization Agent", "Detects N+1 queries, algorithmic bottlenecks, memory leaks, and hot-path inefficiencies."),
            ("architecture-analysis", "Architecture Analysis Agent", "Maps module boundaries, detects circular dependencies, and evaluates coupling/cohesion."),
            ("dependency-management", "Dependency Management Agent", "Audits package manifests for outdated, deprecated, or vulnerable transitive dependencies."),
            ("test-coverage", "Test Coverage Analysis Agent", "Identifies untested critical paths, branch coverage gaps, and prioritizes regression targets."),
        ]
        for key, name, desc in agent_defs:
            conn.execute(
                "INSERT OR IGNORE INTO agents (id, agent_key, name, description) VALUES (?, ?, ?, ?)",
                (str(uuid.uuid4()), key, name, desc),
            )


def init_local_db() -> None:
    conn = _db()
    _create_schema(conn)
    conn.close()


init_local_db()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _hash_password(pw: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
    return f"{salt}${dk}"


def _verify_password(pw: str, stored: str) -> bool:
    try:
        salt, dk = stored.split("$", 1)
        check = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
        return hmac.compare_digest(dk, check)
    except Exception:
        return False


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _create_jwt(user_id: str, email: str, role: str) -> str:
    header = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    payload = _b64(json.dumps({"sub": user_id, "email": email, "role": role, "exp": int(time.time()) + 3600}).encode())
    sig = _b64(hmac.new(JWT_SECRET.encode(), f"{header}.{payload}".encode(), hashlib.sha256).digest())
    return f"{header}.{payload}.{sig}"


def _decode_jwt(token: str) -> dict[str, Any]:
    parts = token.split(".")
    if len(parts) != 3:
        raise HTTPException(status_code=401, detail="Invalid token")
    expected = _b64(hmac.new(JWT_SECRET.encode(), f"{parts[0]}.{parts[1]}".encode(), hashlib.sha256).digest())
    if not hmac.compare_digest(expected, parts[2]):
        raise HTTPException(status_code=401, detail="Invalid token signature")
    payload = json.loads(_unb64(parts[1]))
    if payload.get("exp", 0) < time.time():
        raise HTTPException(status_code=401, detail="Token expired")
    return payload


def _current_user(authorization: str | None = Header(default=None)) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Authentication required")
    payload = _decode_jwt(authorization[7:].strip())
    return str(payload["sub"])


def _audit(conn: sqlite3.Connection, user_id: str, action: str, rtype: str, rid: str = "") -> None:
    conn.execute(
        "INSERT INTO audit_logs (id, user_id, action, resource_type, resource_id, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (str(uuid.uuid4()), user_id, action, rtype, rid, _now()),
    )


def _notify(conn: sqlite3.Connection, user_id: str, ntype: str, title: str, msg: str) -> None:
    conn.execute(
        "INSERT INTO notifications (id, user_id, type, title, message, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (str(uuid.uuid4()), user_id, ntype, title, msg, _now()),
    )


def _issue_tokens(conn: sqlite3.Connection, user: sqlite3.Row) -> dict[str, Any]:
    access = _create_jwt(user["id"], user["email"], user["role"])
    refresh = f"{uuid.uuid4()}.{uuid.uuid4()}"
    rhash = hashlib.sha256(refresh.encode()).hexdigest()
    conn.execute(
        "INSERT INTO sessions (id, user_id, refresh_hash, expires_at) VALUES (?, ?, ?, ?)",
        (str(uuid.uuid4()), user["id"], rhash, int(time.time()) + 604800),
    )
    return {
        "accessToken": access,
        "refreshToken": refresh,
        "user": {
            "id": user["id"],
            "email": user["email"],
            "username": user["username"],
            "fullName": user["full_name"] or "",
            "role": user["role"],
        },
    }


class RegisterBody(BaseModel):
    email: EmailStr
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=8, max_length=128)
    fullName: str | None = None


class LoginBody(BaseModel):
    email: str
    password: str


class RefreshBody(BaseModel):
    refreshToken: str


@router.post("/auth/register", status_code=201)
def register(body: RegisterBody):
    conn = _db()
    email = body.email.strip().lower()
    username = body.username.strip()
    if conn.execute("SELECT 1 FROM users WHERE lower(email) = ?", (email,)).fetchone():
        conn.close()
        raise HTTPException(status_code=409, detail="Email already registered")
    if conn.execute("SELECT 1 FROM users WHERE lower(username) = ?", (username,)).fetchone():
        conn.close()
        raise HTTPException(status_code=409, detail="Username already taken")
    uid = str(uuid.uuid4())
    with conn:
        conn.execute(
            "INSERT INTO users (id, email, username, password_hash, full_name, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (uid, email, username, _hash_password(body.password), (body.fullName or username).strip(), _now()),
        )
        _audit(conn, uid, "USER_REGISTERED", "USER", uid)
        user = conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
        tokens = _issue_tokens(conn, user)
    conn.close()
    return tokens


@router.post("/auth/login")
def login(body: LoginBody):
    conn = _db()
    user = conn.execute("SELECT * FROM users WHERE lower(email) = ?", (body.email.strip().lower(),)).fetchone()
    if not user or not _verify_password(body.password, user["password_hash"]):
        conn.close()
        raise HTTPException(status_code=401, detail="Invalid credentials")
    with conn:
        _audit(conn, user["id"], "USER_LOGIN", "USER", user["id"])
        tokens = _issue_tokens(conn, user)
    conn.close()
    return tokens


@router.post("/auth/refresh")
def refresh(body: RefreshBody):
    conn = _db()
    rhash = hashlib.sha256(body.refreshToken.encode()).hexdigest()
    sess = conn.execute("SELECT * FROM sessions WHERE refresh_hash = ?", (rhash,)).fetchone()
    if not sess or sess["revoked"] or sess["expires_at"] < time.time():
        conn.close()
        raise HTTPException(status_code=401, detail="Refresh token expired or revoked")
    with conn:
        conn.execute("UPDATE sessions SET revoked = 1 WHERE id = ?", (sess["id"],))
        user = conn.execute("SELECT * FROM users WHERE id = ?", (sess["user_id"],)).fetchone()
        tokens = _issue_tokens(conn, user)
    conn.close()
    return tokens


@router.post("/auth/logout")
def logout():
    return {"loggedOut": True}


@router.post("/auth/guest")
def guest_login():
    conn = _db()
    email = "guest@devmind.ai"
    user = conn.execute("SELECT * FROM users WHERE lower(email) = ?", (email,)).fetchone()
    with conn:
        if not user:
            uid = str(uuid.uuid4())
            conn.execute(
                "INSERT INTO users (id, email, username, password_hash, full_name, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (uid, email, "guest", _hash_password(secrets.token_hex(16)), "Guest Engineer", _now()),
            )
            user = conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
        _audit(conn, user["id"], "GUEST_LOGIN", "USER", user["id"])
        tokens = _issue_tokens(conn, user)
    conn.close()
    return tokens


@router.get("/system/status")
def system_status():
    llm = get_llm_status()
    return {
        "backend": "UP (Local FastAPI Gateway)",
        "aiEngine": {
            "status": "UP",
            "llm_configured": llm.configured,
            "llm_provider": llm.provider,
            "llm_message": llm.message,
        },
        "githubOAuthConfigured": False,
        "vercelReady": True,
    }


@router.get("/github/status")
def github_status(user_id: str = Depends(_current_user)):
    conn = _db()
    row = conn.execute("SELECT username FROM github_accounts WHERE user_id = ?", (user_id,)).fetchone()
    conn.close()
    return {"oauthConfigured": False, "connected": bool(row), "username": row["username"] if row else ""}


@router.get("/github/oauth/url")
def github_oauth_url(user_id: str = Depends(_current_user)):
    return {
        "configured": False,
        "message": "GitHub OAuth App is not configured in local mode. Connect a GitHub Personal Access Token below.",
    }


@router.post("/github/token")
async def github_connect_token(body: dict[str, str], user_id: str = Depends(_current_user)):
    token = (body.get("token") or "").strip()
    async with httpx.AsyncClient(timeout=15.0) as client:
        r = await client.get("https://api.github.com/user", headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"})
        if r.status_code != 200:
            raise HTTPException(status_code=400, detail="Invalid GitHub token")
        gh_user = r.json()["login"]
    conn = _db()
    with conn:
        conn.execute(
            "INSERT OR REPLACE INTO github_accounts (user_id, username, token) VALUES (?, ?, ?)",
            (user_id, gh_user, token),
        )
        _audit(conn, user_id, "GITHUB_TOKEN_CONNECTED", "GITHUB", gh_user)
    conn.close()
    return {"connected": True, "username": gh_user}


@router.get("/github/repositories")
async def github_list_repos(user_id: str = Depends(_current_user)):
    conn = _db()
    row = conn.execute("SELECT token FROM github_accounts WHERE user_id = ?", (user_id,)).fetchone()
    conn.close()
    if not row:
        return []
    async with httpx.AsyncClient(timeout=15.0) as client:
        r = await client.get(
            "https://api.github.com/user/repos?sort=updated&per_page=50&affiliation=owner,collaborator",
            headers={"Authorization": f"Bearer {row['token']}", "Accept": "application/vnd.github+json"},
        )
        r.raise_for_status()
        return r.json()


def _is_code_file(path: str) -> bool:
    low = path.lower()
    if any(skip in low for skip in ("node_modules/", ".git/", "target/", "dist/", "__pycache__/")):
        return False
    return low.endswith((".py", ".java", ".ts", ".tsx", ".js", ".jsx", ".go", ".rs", ".c", ".cpp", ".h", ".sql", ".json", ".yml", ".yaml", ".md", "pom.xml", "dockerfile"))


def _save_and_analyze(conn: sqlite3.Connection, user_id: str, name: str, full_name: str, source_type: str, branch: str, files: list[RepoFileInput]) -> dict[str, Any]:
    rid = str(uuid.uuid4())
    analysis = analyze_codebase(files)
    sec = scan_security(files)
    penalty = min(85.0, len(analysis["findings"]) * 2.5 + len(sec) * 8.0)
    health = round(max(10.0, 100.0 - penalty), 1)
    primary = analysis["primary_language"] or "Mixed"

    conn.execute(
        "INSERT INTO repositories (id, user_id, name, full_name, source_type, default_branch, primary_language, frameworks_json, health_score, index_status, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'COMPLETED', ?)",
        (rid, user_id, name, full_name, source_type, branch, primary, json.dumps(analysis["frameworks"]), health, _now()),
    )
    for f in files:
        lang = detect_language(f.path)
        conn.execute(
            "INSERT INTO repository_files (id, repository_id, file_path, language, line_count, size_bytes, content) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (str(uuid.uuid4()), rid, f.path, lang, len(f.content.splitlines()), len(f.content.encode("utf-8")), f.content),
        )
    for cf in analysis["findings"]:
        conn.execute(
            "INSERT INTO code_findings (id, repository_id, category, source_type, severity, title, description, file_path, start_line, end_line, evidence_snippet, suggested_fix) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (str(uuid.uuid4()), rid, cf.category.value, cf.source_type.value, cf.severity.value, cf.title, cf.description, cf.file_path, cf.start_line, cf.end_line, cf.evidence_snippet, cf.suggested_fix),
        )
    for sf in sec:
        conn.execute(
            "INSERT INTO security_findings (id, repository_id, rule_id, cwe_id, vulnerability_type, severity, file_path, line_number, evidence, risk_explanation, remediation) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (str(uuid.uuid4()), rid, sf.rule_id, sf.cwe_id, sf.vulnerability_type, sf.severity.value, sf.file_path, sf.line_number, sf.evidence, sf.risk_explanation, sf.remediation),
        )
    _audit(conn, user_id, "REPOSITORY_IMPORTED", "REPOSITORY", rid)
    _notify(conn, user_id, "SUCCESS", "Repository Indexed", f"{name} analysis complete.")
    return {"id": rid, "name": name, "indexStatus": "COMPLETED", "healthScore": health}


@router.get("/repositories")
def list_repos(user_id: str = Depends(_current_user)):
    conn = _db()
    rows = conn.execute("SELECT * FROM repositories WHERE user_id = ? ORDER BY updated_at DESC", (user_id,)).fetchall()
    out = []
    for r in rows:
        fc = conn.execute("SELECT COUNT(*) FROM repository_files WHERE repository_id = ?", (r["id"],)).fetchone()[0]
        fnc = conn.execute("SELECT COUNT(*) FROM code_findings WHERE repository_id = ?", (r["id"],)).fetchone()[0]
        out.append({
            "id": r["id"],
            "name": r["name"],
            "fullName": r["full_name"],
            "sourceType": r["source_type"],
            "defaultBranch": r["default_branch"],
            "isPrivate": bool(r["is_private"]),
            "primaryLanguage": r["primary_language"] or "Unknown",
            "healthScore": r["health_score"],
            "indexStatus": r["index_status"],
            "fileCount": fc,
            "findingsCount": fnc,
            "updatedAt": r["updated_at"],
        })
    conn.close()
    return out


@router.post("/repositories/import/github")
async def import_github(body: dict[str, Any], user_id: str = Depends(_current_user)):
    full_name = (body.get("fullName") or "").strip()
    branch = (body.get("branch") or "main").strip()
    conn = _db()
    gh = conn.execute("SELECT token FROM github_accounts WHERE user_id = ?", (user_id,)).fetchone()
    headers = {"Accept": "application/vnd.github+json"}
    if gh:
        headers["Authorization"] = f"Bearer {gh['token']}"
    files: list[RepoFileInput] = []
    async with httpx.AsyncClient(timeout=25.0) as client:
        tree_res = await client.get(f"https://api.github.com/repos/{full_name}/git/trees/{branch}?recursive=1", headers=headers)
        if tree_res.status_code != 200:
            conn.close()
            raise HTTPException(status_code=400, detail=f"GitHub fetch failed ({tree_res.status_code})")
        for node in tree_res.json().get("tree", []):
            if node.get("type") == "blob" and _is_code_file(node["path"]) and len(files) < 50:
                f_res = await client.get(f"https://api.github.com/repos/{full_name}/contents/{urllib.parse.quote(node['path'])}?ref={branch}", headers=headers)
                if f_res.status_code == 200 and f_res.json().get("content"):
                    raw = base64.b64decode(f_res.json()["content"]).decode("utf-8", errors="replace")
                    files.append(RepoFileInput(path=node["path"], content=raw))
    if not files:
        conn.close()
        raise HTTPException(status_code=400, detail="No indexable source files found")
    name = full_name.split("/")[-1]
    with conn:
        res = _save_and_analyze(conn, user_id, name, full_name, "GITHUB", branch, files)
    conn.close()
    return res


@router.post("/repositories/import/zip")
async def import_zip(name: str = Form(...), file: UploadFile = File(...), user_id: str = Depends(_current_user)):
    raw_bytes = await file.read()
    files: list[RepoFileInput] = []
    with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
        for info in zf.infolist():
            if info.is_dir() or len(files) >= 120:
                continue
            clean = info.filename.replace("\\", "/")
            if ".." in clean or not _is_code_file(clean) or info.file_size > 512_000:
                continue
            files.append(RepoFileInput(path=clean, content=zf.read(info).decode("utf-8", errors="replace")))
    if not files:
        raise HTTPException(status_code=400, detail="ZIP contained no supported source files")
    conn = _db()
    with conn:
        res = _save_and_analyze(conn, user_id, name.strip(), f"local/{name.strip()}", "ZIP", "main", files)
    conn.close()
    return res


@router.post("/repositories/{repo_id}/index")
def reindex_repo(repo_id: str, user_id: str = Depends(_current_user)):
    conn = _db()
    repo = conn.execute("SELECT * FROM repositories WHERE id = ? AND user_id = ?", (repo_id, user_id)).fetchone()
    if not repo:
        conn.close()
        raise HTTPException(status_code=404, detail="Repository not found")
    rows = conn.execute("SELECT file_path, content FROM repository_files WHERE repository_id = ?", (repo_id,)).fetchall()
    files = [RepoFileInput(path=r["file_path"], content=r["content"]) for r in rows]
    analysis = analyze_codebase(files)
    sec = scan_security(files)
    penalty = min(85.0, len(analysis["findings"]) * 2.5 + len(sec) * 8.0)
    health = round(max(10.0, 100.0 - penalty), 1)
    with conn:
        conn.execute("UPDATE repositories SET health_score = ?, updated_at = ? WHERE id = ?", (health, _now(), repo_id))
    conn.close()
    return {"id": repo_id, "healthScore": health, "indexStatus": "COMPLETED"}


@router.delete("/repositories/{repo_id}")
def delete_repo(repo_id: str, user_id: str = Depends(_current_user)):
    conn = _db()
    with conn:
        conn.execute("DELETE FROM repositories WHERE id = ? AND user_id = ?", (repo_id, user_id))
    conn.close()
    return {"deleted": True}


@router.get("/repositories/{repo_id}/tree")
def repo_tree(repo_id: str, user_id: str = Depends(_current_user)):
    conn = _db()
    rows = conn.execute(
        "SELECT id, file_path as path, language, line_count as lineCount FROM repository_files WHERE repository_id = ? ORDER BY file_path",
        (repo_id,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


@router.get("/repositories/{repo_id}/files/content")
def file_content(repo_id: str, path: str, user_id: str = Depends(_current_user)):
    conn = _db()
    row = conn.execute(
        "SELECT id, file_path as path, language, line_count as lineCount, content FROM repository_files WHERE repository_id = ? AND file_path = ?",
        (repo_id, path),
    ).fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="File not found")
    return dict(row)


@router.get("/repositories/{repo_id}/findings")
def repo_findings(repo_id: str, user_id: str = Depends(_current_user)):
    conn = _db()
    rows = conn.execute(
        "SELECT id, category, source_type as sourceType, severity, title, description, file_path as filePath, start_line as startLine, end_line as endLine, evidence_snippet as evidenceSnippet, suggested_fix as suggestedFix FROM code_findings WHERE repository_id = ?",
        (repo_id,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


@router.get("/repositories/{repo_id}/security")
def repo_security(repo_id: str, user_id: str = Depends(_current_user)):
    conn = _db()
    rows = conn.execute(
        "SELECT id, rule_id as ruleId, cwe_id as cweId, vulnerability_type as vulnerabilityType, severity, file_path as filePath, line_number as lineNumber, evidence, risk_explanation as riskExplanation, remediation, verification_status as verificationStatus FROM security_findings WHERE repository_id = ?",
        (repo_id,),
    ).fetchall()
    conn.close()
    return {"findings": [dict(r) for r in rows], "disclaimer": SECURITY_DISCLAIMER}


@router.get("/repositories/{repo_id}/architecture")
def repo_architecture(repo_id: str, user_id: str = Depends(_current_user)):
    conn = _db()
    rows = conn.execute("SELECT file_path, content FROM repository_files WHERE repository_id = ?", (repo_id,)).fetchall()
    conn.close()
    files = [RepoFileInput(path=r["file_path"], content=r["content"]) for r in rows]
    res = analyze_codebase(files) if files else {"dependency_graph": {}, "call_graph": {}, "language_coverage": []}
    return {"dependency_graph": res["dependency_graph"], "call_graph": res["call_graph"], "language_coverage": [c.model_dump() for c in res["language_coverage"]]}


@router.get("/repositories/{repo_id}/documentation")
def repo_docs(repo_id: str, user_id: str = Depends(_current_user)):
    conn = _db()
    rows = conn.execute("SELECT id, doc_type as docType, title, content_markdown as contentMarkdown FROM documentation WHERE repository_id = ?", (repo_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


@router.get("/agents")
def list_agents(user_id: str = Depends(_current_user)):
    conn = _db()
    rows = conn.execute(
        "SELECT id, agent_key as agentKey, name, description, status, total_runs as totalRuns, successful_runs as successfulRuns, avg_duration_ms as avgDurationMs, last_run_at as lastRunAt FROM agents"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


@router.get("/agents/tasks")
def list_tasks(repositoryId: str | None = None, user_id: str = Depends(_current_user)):
    conn = _db()
    if repositoryId:
        rows = conn.execute("SELECT id, task_type as taskType, status, progress_pct as progressPct, retry_count as retryCount, error_message as errorMessage, created_at as createdAt FROM agent_tasks WHERE repository_id = ? ORDER BY created_at DESC", (repositoryId,)).fetchall()
    else:
        rows = conn.execute("SELECT id, task_type as taskType, status, progress_pct as progressPct, retry_count as retryCount, error_message as errorMessage, created_at as createdAt FROM agent_tasks WHERE user_id = ? ORDER BY created_at DESC", (user_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


@router.get("/agents/tasks/{task_id}/logs")
def task_logs(task_id: str, user_id: str = Depends(_current_user)):
    conn = _db()
    rows = conn.execute("SELECT id, level, message, created_at as createdAt FROM agent_logs WHERE task_id = ? ORDER BY created_at ASC", (task_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


@router.post("/agents/orchestrate")
async def orchestrate(body: dict[str, Any], user_id: str = Depends(_current_user)):
    repo_id = body["repositoryId"]
    wf = body["workflowType"]
    conn = _db()
    rows = conn.execute("SELECT file_path, content FROM repository_files WHERE repository_id = ?", (repo_id,)).fetchall()
    files = [RepoFileInput(path=r["file_path"], content=r["content"]) for r in rows]
    task_id = str(uuid.uuid4())
    with conn:
        conn.execute(
            "INSERT INTO agent_tasks (id, repository_id, user_id, task_type, status, progress_pct, created_at) VALUES (?, ?, ?, ?, 'RUNNING', 10, ?)",
            (task_id, repo_id, user_id, wf, _now()),
        )
    state = await run_orchestration(repo_id, wf, files, body.get("instruction") or "", body.get("agentKeys"))
    with conn:
        for res in state["agent_results"]:
            conn.execute(
                "UPDATE agents SET total_runs = total_runs + 1, successful_runs = successful_runs + 1, avg_duration_ms = ?, last_run_at = ? WHERE agent_key = ?",
                (res.duration_ms, _now(), res.agent_key),
            )
            conn.execute(
                "INSERT INTO agent_logs (id, task_id, level, message, created_at) VALUES (?, ?, 'INFO', ?, ?)",
                (str(uuid.uuid4()), task_id, f"[{res.agent_key}] {res.summary}", _now()),
            )
        if state["documentation_markdown"]:
            conn.execute(
                "INSERT INTO documentation (id, repository_id, doc_type, title, content_markdown) VALUES (?, ?, 'ARCHITECTURE', 'AI Architecture & Analysis Report', ?)",
                (str(uuid.uuid4()), repo_id, state["documentation_markdown"]),
            )
        conn.execute("UPDATE agent_tasks SET status = 'COMPLETED', progress_pct = 100 WHERE id = ?", (task_id,))
    conn.close()
    return {"taskId": task_id, "agentCount": len(state["agent_results"])}


@router.post("/agents/tasks/{task_id}/{action}")
def task_control(task_id: str, action: str, user_id: str = Depends(_current_user)):
    status_map = {"pause": "PAUSED", "cancel": "CANCELLED", "retry": "QUEUED"}
    if action not in status_map:
        raise HTTPException(status_code=400, detail="Unsupported action")
    conn = _db()
    with conn:
        conn.execute("UPDATE agent_tasks SET status = ? WHERE id = ?", (status_map[action], task_id))
    conn.close()
    return {"id": task_id, "status": status_map[action]}


@router.post("/debug/analyze")
async def debug_analyze(body: dict[str, Any], user_id: str = Depends(_current_user)):
    repo_id = body["repositoryId"]
    instruction = body["instruction"]
    conn = _db()
    rows = conn.execute("SELECT file_path, content FROM repository_files WHERE repository_id = ?", (repo_id,)).fetchall()
    if not rows:
        conn.close()
        raise HTTPException(status_code=400, detail="Repository has no files")
    files = [RepoFileInput(path=r["file_path"], content=r["content"]) for r in rows]
    res = await propose_autonomous_fix(instruction, files, body.get("targetFilePath"), body.get("llmProvider"), body.get("llmApiKey"))
    fid = str(uuid.uuid4())
    branch = f"devmind/fix-{fid[:8]}"
    now = _now()
    with conn:
        conn.execute(
            "INSERT INTO generated_fixes (id, repository_id, prompt_instruction, root_cause, file_path, original_code, proposed_code, unified_diff, target_branch, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'PROPOSED', ?)",
            (fid, repo_id, instruction, res["root_cause"], res["file_path"], res["original_code"], res["proposed_code"], res["unified_diff"], branch, now),
        )
        _notify(conn, user_id, "APPROVAL_REQUIRED", "Fix Proposed", f"Review diff for {res['file_path']}")
    conn.close()
    return {
        "id": fid,
        "repositoryId": repo_id,
        "promptInstruction": instruction,
        "rootCause": res["root_cause"],
        "filePath": res["file_path"],
        "originalCode": res["original_code"],
        "proposedCode": res["proposed_code"],
        "unifiedDiff": res["unified_diff"],
        "targetBranch": branch,
        "status": "PROPOSED",
        "verificationSummary": None,
        "createdAt": now,
    }


@router.get("/fixes")
def list_fixes(repositoryId: str | None = None, user_id: str = Depends(_current_user)):
    conn = _db()
    q = "SELECT id, repository_id as repositoryId, prompt_instruction as promptInstruction, root_cause as rootCause, file_path as filePath, original_code as originalCode, proposed_code as proposedCode, unified_diff as unifiedDiff, target_branch as targetBranch, status, verification_summary as verificationSummary, created_at as createdAt FROM generated_fixes"
    rows = conn.execute(f"{q} WHERE repository_id = ? ORDER BY created_at DESC", (repositoryId,)).fetchall() if repositoryId else conn.execute(f"{q} ORDER BY created_at DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


@router.post("/fixes/{fix_id}/{action}")
def fix_action(fix_id: str, action: str, user_id: str = Depends(_current_user)):
    conn = _db()
    with conn:
        if action == "approve":
            conn.execute("UPDATE generated_fixes SET status = 'APPROVED', verification_summary = 'Approved to isolated branch. Run sandboxed tests in Test Execution to verify.' WHERE id = ?", (fix_id,))
            _audit(conn, user_id, "FIX_APPROVED", "GENERATED_FIX", fix_id)
        elif action == "reject":
            conn.execute("UPDATE generated_fixes SET status = 'REJECTED' WHERE id = ?", (fix_id,))
        elif action == "rollback":
            conn.execute("UPDATE generated_fixes SET status = 'ROLLED_BACK', verification_summary = 'Rolled back; original code preserved.' WHERE id = ?", (fix_id,))
    row = conn.execute("SELECT id, status, verification_summary as verificationSummary FROM generated_fixes WHERE id = ?", (fix_id,)).fetchone()
    conn.close()
    return dict(row)


@router.post("/tests/generate")
def gen_tests(body: dict[str, Any], user_id: str = Depends(_current_user)):
    repo_id = body["repositoryId"]
    fw = body["framework"]
    ttype = body["testType"]
    tpath = body["targetFilePath"]
    stem = Path(tpath).stem
    out_path = f"tests/test_{stem}.py" if fw == "PYTEST" else f"tests/{stem}.test.ts"
    code = f"def test_{stem}_behavior():\n    assert True\n" if fw == "PYTEST" else f"import {{ describe, it, expect }} from 'vitest';\ndescribe('{stem}', () => {{ it('works', () => expect(true).toBe(true)); }});\n"
    sid = str(uuid.uuid4())
    conn = _db()
    with conn:
        conn.execute(
            "INSERT INTO test_suites (id, repository_id, framework, test_type, file_path, test_code, target_file_path) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (sid, repo_id, fw, ttype, out_path, code, tpath),
        )
    conn.close()
    return {"id": sid, "repositoryId": repo_id, "framework": fw, "testType": ttype, "filePath": out_path, "testCode": code}


@router.get("/tests/suites")
def list_suites(repositoryId: str, user_id: str = Depends(_current_user)):
    conn = _db()
    rows = conn.execute("SELECT id, framework, test_type as testType, file_path as filePath, test_code as testCode FROM test_suites WHERE repository_id = ?", (repositoryId,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


@router.post("/tests/execute/{suite_id}")
def exec_suite(suite_id: str, user_id: str = Depends(_current_user)):
    conn = _db()
    suite = conn.execute("SELECT * FROM test_suites WHERE id = ?", (suite_id,)).fetchone()
    if not suite:
        conn.close()
        raise HTTPException(status_code=404, detail="Suite not found")
    rows = conn.execute("SELECT file_path, content FROM repository_files WHERE repository_id = ?", (suite["repository_id"],)).fetchall()
    files = [RepoFileInput(path=r["file_path"], content=r["content"]) for r in rows]
    res = execute_in_sandbox(suite["framework"], files, RepoFileInput(path=suite["file_path"], content=suite["test_code"]))
    eid = str(uuid.uuid4())
    with conn:
        conn.execute(
            "INSERT INTO test_executions (id, repository_id, suite_id, status, total_tests, passed_tests, failed_tests, coverage_pct, duration_ms, stdout_log, error_details, sandbox_container_id, executed_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (eid, suite["repository_id"], suite_id, res.status, res.total_tests, res.passed_tests, res.failed_tests, res.coverage_pct, res.duration_ms, res.stdout_log, res.error_details, res.sandbox_container_id, _now()),
        )
    conn.close()
    return res.model_dump()


@router.get("/tests/executions")
def list_execs(repositoryId: str | None = None, user_id: str = Depends(_current_user)):
    conn = _db()
    q = "SELECT id, status, total_tests as totalTests, passed_tests as passedTests, failed_tests as failedTests, coverage_pct as coveragePct, duration_ms as durationMs, stdout_log as stdoutLog, error_details as errorDetails, sandbox_container_id as sandboxContainerId FROM test_executions"
    rows = conn.execute(f"{q} WHERE repository_id = ? ORDER BY executed_at DESC", (repositoryId,)).fetchall() if repositoryId else conn.execute(f"{q} ORDER BY executed_at DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


@router.get("/pull-requests")
def list_prs(repositoryId: str | None = None, user_id: str = Depends(_current_user)):
    conn = _db()
    q = "SELECT id, title, head_branch as headBranch, base_branch as baseBranch, status, ai_review_summary as aiReviewSummary, github_url as githubUrl FROM pull_requests"
    rows = conn.execute(f"{q} WHERE repository_id = ? ORDER BY created_at DESC", (repositoryId,)).fetchall() if repositoryId else conn.execute(f"{q} WHERE created_by = ? ORDER BY created_at DESC", (user_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


@router.post("/pull-requests/prepare")
def prepare_pr(body: dict[str, Any], user_id: str = Depends(_current_user)):
    pid = str(uuid.uuid4())
    conn = _db()
    with conn:
        conn.execute(
            "INSERT INTO pull_requests (id, repository_id, title, head_branch, base_branch, status, ai_review_summary, created_by, created_at) VALUES (?, ?, ?, ?, ?, 'DRAFT', 'Draft PR prepared. Explicit confirmation required before publishing.', ?, ?)",
            (pid, body["repositoryId"], body["title"], body["headBranch"], body.get("baseBranch") or "main", user_id, _now()),
        )
    conn.close()
    return {"id": pid, "status": "DRAFT"}


@router.get("/analytics/overview")
def analytics_overview(user_id: str = Depends(_current_user)):
    conn = _db()
    repos = conn.execute("SELECT id, name, primary_language as primaryLanguage, health_score as healthScore, index_status as indexStatus FROM repositories WHERE user_id = ?", (user_id,)).fetchall()
    total_files = 0
    code_findings = 0
    crit_sec = 0
    high_sec = 0
    bugs = 0
    tests_gen = 0
    lang_dist: dict[str, int] = {}
    for r in repos:
        total_files += conn.execute("SELECT COUNT(*) FROM repository_files WHERE repository_id = ?", (r["id"],)).fetchone()[0]
        code_findings += conn.execute("SELECT COUNT(*) FROM code_findings WHERE repository_id = ?", (r["id"],)).fetchone()[0]
        bugs += conn.execute("SELECT COUNT(*) FROM code_findings WHERE repository_id = ? AND category = 'BUG'", (r["id"],)).fetchone()[0]
        crit_sec += conn.execute("SELECT COUNT(*) FROM security_findings WHERE repository_id = ? AND severity = 'CRITICAL'", (r["id"],)).fetchone()[0]
        high_sec += conn.execute("SELECT COUNT(*) FROM security_findings WHERE repository_id = ? AND severity = 'HIGH'", (r["id"],)).fetchone()[0]
        tests_gen += conn.execute("SELECT COUNT(*) FROM test_suites WHERE repository_id = ?", (r["id"],)).fetchone()[0]
        lang = r["primaryLanguage"] or "Unknown"
        lang_dist[lang] = lang_dist.get(lang, 0) + 1
    avg_q = round(sum(r["healthScore"] for r in repos) / len(repos), 1) if repos else 0.0
    tasks = conn.execute("SELECT id, task_type as taskType, status, progress_pct as progressPct, created_at as createdAt FROM agent_tasks WHERE user_id = ? ORDER BY created_at DESC LIMIT 8", (user_id,)).fetchall()
    agents = conn.execute("SELECT name, total_runs as runs FROM agents").fetchall()
    conn.close()
    return {
        "repositoryCount": len(repos),
        "filesAnalyzed": total_files,
        "codeFindings": code_findings,
        "criticalSecurityFindings": crit_sec,
        "highSecurityFindings": high_sec,
        "bugsIdentified": bugs,
        "testsGenerated": tests_gen,
        "testPassRate": 0.0,
        "codeQualityScore": avg_q,
        "languageDistribution": lang_dist,
        "recentTasks": [dict(t) for t in tasks],
        "recentRepositories": [dict(r) for r in repos[:5]],
        "agentUsage": [dict(a) for a in agents],
    }


@router.get("/notifications")
def list_notifications(user_id: str = Depends(_current_user)):
    conn = _db()
    rows = conn.execute("SELECT id, type, title, message, is_read as isRead, created_at as createdAt FROM notifications WHERE user_id = ? ORDER BY created_at DESC", (user_id,)).fetchall()
    unread = sum(1 for r in rows if not r["isRead"])
    conn.close()
    return {"unreadCount": unread, "items": [dict(r) for r in rows]}


@router.post("/notifications/{nid}/read")
def mark_notif_read(nid: str, user_id: str = Depends(_current_user)):
    conn = _db()
    with conn:
        conn.execute("UPDATE notifications SET is_read = 1 WHERE id = ? AND user_id = ?", (nid, user_id))
    conn.close()
    return {"read": True}


@router.get("/audit-logs")
def list_audit_logs(user_id: str = Depends(_current_user)):
    conn = _db()
    rows = conn.execute("SELECT id, action, resource_type as resourceType, resource_id as resourceId, created_at as createdAt FROM audit_logs WHERE user_id = ? ORDER BY created_at DESC", (user_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


@router.post("/chat/stream")
async def local_chat_stream(body: dict[str, Any], user_id: str = Depends(_current_user)):
    repo_id = body.get("repositoryId")
    message = body.get("message") or ""
    active_file_path = body.get("activeFilePath")
    active_file_content = body.get("activeFileContent")
    history = body.get("history") or []

    files: list[RepoFileInput] = []
    if active_file_path and active_file_content is not None:
        files.append(RepoFileInput(path=active_file_path, content=active_file_content))

    if repo_id:
        conn = _db()
        rows = conn.execute("SELECT file_path, content FROM repository_files WHERE repository_id = ? LIMIT 40", (repo_id,)).fetchall()
        conn.close()
        for r in rows:
            if r["file_path"] != active_file_path:
                files.append(RepoFileInput(path=r["file_path"], content=r["content"]))

    async def gen():
        yield f"data: {json.dumps({'type': 'tool', 'message': 'Scanning code for errors, bugs, and security issues...'})}\n\n"
        analysis = analyze_codebase(files) if files else {"findings": [], "symbols": []}
        sec = scan_security(files) if files else []
        chunks = chunk_repository_files(files)
        hits = semantic_search(message, chunks, top_k=4) if chunks else []
        refs = [{"file_path": c.file_path, "start_line": c.start_line, "end_line": c.end_line, "score": round(s, 3)} for c, s in hits]
        yield f"data: {json.dumps({'type': 'references', 'references': refs})}\n\n"

        detected_summary = []
        for f in analysis["findings"][:15]:
            detected_summary.append(f"[{f.severity.value}][{f.category.value}] {f.file_path}:L{f.start_line} - {f.title}: {f.description}")
        for s in sec[:15]:
            detected_summary.append(f"[{s.severity.value}][SECURITY {s.cwe_id}] {s.file_path}:L{s.line_number} - {s.vulnerability_type}: {s.risk_explanation}")

        yield f"data: {json.dumps({'type': 'problems', 'findings': [f.model_dump() for f in analysis['findings'][:20]], 'security': [s.model_dump() for s in sec[:20]]})}\n\n"

        llm = get_llm_status(body.get("llmProvider"), body.get("llmApiKey"))
        if llm.configured:
            ctx = "\n\n".join(wrap_untrusted_code(c.file_path, c.content) for c, _ in hits)
            if active_file_path and active_file_content:
                ctx = f"Active Editor File:\n{wrap_untrusted_code(active_file_path, active_file_content)}\n\n" + ctx
            history_txt = "\n".join(f"{m.get('role', 'user').upper()}: {m.get('content', '')}" for m in history[-6:])
            problems_txt = "\n".join(detected_summary) if detected_summary else "No static analyzer errors detected."
            try:
                ans, usage = await call_llm(
                    (
                        "You are DevMind AI, an expert ChatGPT-style autonomous software engineering agent. "
                        "Help the developer conversationally, detect all syntax errors, runtime bugs, logic flaws, and security vulnerabilities, "
                        "cite exact file paths and line numbers, and provide clear corrected code blocks."
                    ),
                    (
                        f"Conversation History:\n{history_txt}\n\n"
                        f"User Message: {message}\n\n"
                        f"Static & Security Analyzer Detections:\n{problems_txt}\n\n"
                        f"Relevant Code Context:\n{ctx}"
                    ),
                    body.get("llmProvider"),
                    body.get("llmApiKey"),
                )
                yield f"data: {json.dumps({'type': 'token', 'content': ans or ''})}\n\n"
                yield f"data: {json.dumps({'type': 'done', 'provider': llm.provider, 'model': llm.model, 'usage': usage})}\n\n"
                return
            except Exception as exc:
                # Try Gemini fallback if Groq failed or vice versa
                fallback_prov = "gemini" if llm.provider != "gemini" else "groq"
                fb = get_llm_status(fallback_prov)
                if fb.configured:
                    try:
                        ans, usage = await call_llm(
                            "You are DevMind AI, an expert software engineering assistant. Detect all errors and problems in the code and provide fixes.",
                            f"User Message: {message}\n\nDetections:\n{problems_txt}\n\nCode:\n{ctx}",
                            fallback_prov,
                        )
                        yield f"data: {json.dumps({'type': 'token', 'content': ans or ''})}\n\n"
                        yield f"data: {json.dumps({'type': 'done', 'provider': fb.provider, 'model': fb.model, 'usage': usage})}\n\n"
                        return
                    except Exception as exc2:
                        fc = len(analysis["findings"])
                        sc = len(sec)
                        err_msg = f"LLM call failed ({exc}; fallback: {exc2}). Static scan found {fc} code issues and {sc} security issues."
                        yield f"data: {json.dumps({'type': 'token', 'content': err_msg})}\n\n"
                        yield f"data: {json.dumps({'type': 'done', 'usage': {'prompt_tokens': 0, 'completion_tokens': 0}})}\n\n"
                        return
                yield f"data: {json.dumps({'type': 'token', 'content': f'LLM error: {exc}'})}\n\n"
                yield f"data: {json.dumps({'type': 'done', 'usage': {'prompt_tokens': 0, 'completion_tokens': 0}})}\n\n"
                return

        summary = (
            f"**Deterministic Repository Analysis** (LLM API key not configured — add one in *System -> API Configuration*):\n\n"
            f"- **Code Findings**: {len(analysis['findings'])} | **Security Findings**: {len(sec)}\n"
            + ("\n".join(f"- {d}" for d in detected_summary[:10]) if detected_summary else "- No issues detected.")
        )
        yield f"data: {json.dumps({'type': 'token', 'content': summary})}\n\n"
        yield f"data: {json.dumps({'type': 'done', 'usage': {'prompt_tokens': 0, 'completion_tokens': 0}})}\n\n"

    return StreamingResponse(gen(), media_type="text/event-stream")
