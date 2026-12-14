# DEVMIND AI — Security Architecture & Threat Model

## 1. Authentication & Session Security
- Passwords hashed with **BCrypt** (cost factor 12).
- Short-lived **JWT** access tokens (HMAC-SHA256 / 15-minute expiry) + **Refresh Token Rotation** stored hashed (`SHA-256`) in `sessions` table with revocation support.
- Per-IP and per-user **Rate Limiting** backed by Redis.
- Comprehensive **Audit Logging** (`audit_logs`) for logins, repo imports, fix approvals, sandbox runs, and GitHub writes.

## 2. Secret & Credential Protection
- `.env` files are excluded via `.gitignore`; only `.env.example` is committed.
- GitHub OAuth tokens and user-provided API keys are encrypted at rest using AES-GCM (`APP_ENCRYPTION_KEY`) before persisting to PostgreSQL.
- API responses never return raw tokens or secrets; only masked indicators (`ghp_****1234` or `configured: true/false`).

## 3. Untrusted Repository Sandbox
- **Zero host execution**: Uploaded or cloned repository code is never executed on the host OS.
- Test execution runs in ephemeral Docker containers:
  - `--network=none` (no internet or local metadata access)
  - `--read-only` root filesystem with tmpfs `/tmp` (`size=64m,noexec`)
  - `--cpus=1.0`, `--memory=512m`, `--pids-limit=128`
  - `--cap-drop=ALL`, `--security-opt=no-new-privileges`
  - Hard timeout (60s) + guaranteed container cleanup (`--rm`).
- Docker socket is never mounted inside test execution containers.

## 4. Prompt Injection & Unsafe AI Action Defenses
- All repository file contents, commit messages, and PR comments passed to LLMs are wrapped in explicit `<untrusted_repository_data>` delimiters with system-level instruction isolation.
- Agent outputs are validated against strict **Pydantic schemas** before persistence or execution.
- **Human-in-the-loop checkpoints**:
  - Original source files are never overwritten without explicit user approval.
  - Approved fixes apply to an isolated branch (`devmind/fix-<id>`), never directly to `main`.
  - GitHub pushes, PR creation, and review comments require explicit user confirmation; auto-merge is disabled.

## 5. Multi-Tenant & Cross-User Isolation
- Every repository, finding, task, fix, and test execution is scoped by `user_id` and verified in Spring Security / service-layer authorization checks.
- Path traversal protection (`Path.normalize()` + prefix check) on all ZIP/file uploads and file tree queries.
