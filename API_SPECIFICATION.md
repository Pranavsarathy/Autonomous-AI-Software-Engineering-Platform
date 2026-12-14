# DEVMIND AI — REST & WebSocket API Specification

Base URL: `/api/v1` (configured via `VITE_API_URL` on Vercel)
WebSocket URL: `/ws` (STOMP / raw WS via `VITE_WS_URL`)

## 1. Authentication & User Profile
- `POST /api/v1/auth/register` — Register user (BCrypt hash, returns JWT + refresh token)
- `POST /api/v1/auth/login` — Authenticate user, create session, issue JWT + refresh token
- `POST /api/v1/auth/refresh` — Rotate refresh token & issue new access JWT
- `POST /api/v1/auth/logout` — Revoke active session refresh token
- `GET /api/v1/auth/me` — Get current user profile & connected integrations

## 2. GitHub Integration & OAuth
- `GET /api/v1/github/oauth/url` — Generate GitHub OAuth authorization URL (or setup status if unconfigured)
- `POST /api/v1/github/oauth/callback` — Exchange OAuth code for token & store encrypted
- `POST /api/v1/github/token` — Connect Personal Access Token (validated against GitHub API)
- `GET /api/v1/github/repositories` — List user's public & private GitHub repositories
- `GET /api/v1/github/repositories/{owner}/{repo}/branches` — List branches
- `GET /api/v1/github/repositories/{owner}/{repo}/commits` — Commit history
- `GET /api/v1/github/repositories/{owner}/{repo}/pulls` — List pull requests

## 3. Repositories & Code Explorer
- `GET /api/v1/repositories` — List user repositories with pagination & health stats
- `POST /api/v1/repositories/import/github` — Import & index a GitHub repository
- `POST /api/v1/repositories/import/zip` — Upload & index a ZIP archive
- `POST /api/v1/repositories/import/files` — Upload local project files
- `GET /api/v1/repositories/{id}` — Repository details, languages, frameworks, health
- `DELETE /api/v1/repositories/{id}` — Delete repository and cascade index
- `GET /api/v1/repositories/{id}/tree` — Hierarchical file tree
- `GET /api/v1/repositories/{id}/files/content?path=...` — Get file source + line analysis
- `GET /api/v1/repositories/{id}/search?q=...&mode=symbol|semantic` — Symbol & RAG semantic search
- `POST /api/v1/repositories/{id}/index` — Trigger incremental or full re-indexing

## 4. Multi-Agent Orchestration & Tasks
- `GET /api/v1/agents` — List all 12 agents with live status & metrics
- `GET /api/v1/agents/tasks` — List agent tasks (filterable by repository, status, agent)
- `POST /api/v1/agents/orchestrate` — Launch multi-agent workflow (full analysis, review, security, debug, docs)
- `GET /api/v1/agents/tasks/{taskId}` — Get task details & structured outputs
- `GET /api/v1/agents/tasks/{taskId}/logs` — Stream/fetch execution logs
- `POST /api/v1/agents/tasks/{taskId}/pause` — Pause task
- `POST /api/v1/agents/tasks/{taskId}/cancel` — Cancel task
- `POST /api/v1/agents/tasks/{taskId}/retry` — Retry failed/cancelled task

## 5. Code Intelligence & Security
- `GET /api/v1/repositories/{id}/findings` — List deterministic & AI code findings
- `GET /api/v1/repositories/{id}/security` — List security findings with CWE, severity, evidence
- `GET /api/v1/repositories/{id}/architecture` — Module & dependency graph
- `POST /api/v1/repositories/{id}/explain` — Explain file, function, class, or full repo

## 6. Autonomous Debugging & Fixes
- `POST /api/v1/debug/analyze` — Run autonomous debugging workflow on instruction (e.g. "Find and fix the login authentication bug")
- `GET /api/v1/fixes` — List generated fixes
- `GET /api/v1/fixes/{fixId}` — Fix details, root cause, before/after code, unified diff
- `POST /api/v1/fixes/{fixId}/approve` — Approve fix -> apply to isolated branch -> generate & run sandboxed tests -> verify
- `POST /api/v1/fixes/{fixId}/reject` — Reject proposed fix
- `POST /api/v1/fixes/{fixId}/regenerate` — Regenerate alternative fix
- `POST /api/v1/fixes/{fixId}/rollback` — Rollback approved fix

## 7. Automated Testing & Sandbox Execution
- `POST /api/v1/tests/generate` — Generate unit/integration/regression/edge tests
- `GET /api/v1/tests/suites` — List generated test suites
- `POST /api/v1/tests/execute/{suiteId}` — Execute test suite in isolated Docker sandbox
- `GET /api/v1/tests/executions` — List test execution reports & coverage

## 8. GitHub Automation & Pull Requests
- `POST /api/v1/pull-requests/prepare` — Prepare draft PR & AI review summary (never auto-merges)
- `POST /api/v1/pull-requests/{id}/publish` — Explicitly publish confirmed PR/comments to GitHub
- `GET /api/v1/pull-requests` — List pull requests

## 9. AI Developer Chat, Analytics, Notifications & System
- `POST /api/v1/chat/stream` — SSE streaming repository-aware AI assistant with tool calling
- `GET /api/v1/analytics/overview` — Real aggregated metrics & chart series
- `GET /api/v1/notifications` — User notifications & unread count
- `GET /api/v1/system/status` — Health & configuration status of LLM, GitHub, Sandbox, DB, Redis
- `PUT /api/v1/system/config` — Update user-scoped API/provider configuration
