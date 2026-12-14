# DEVMIND AI — System Architecture

## 1. Architectural Overview & Vercel Hosting Strategy

DevMind AI is an enterprise-grade Autonomous AI Software Engineering Platform designed with a **decoupled hybrid cloud topology** optimized for **Vercel** frontend hosting and containerized backend/AI/sandbox services:

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         VERCEL EDGE NETWORK                             │
│  React 18 + TypeScript + Vite + Tailwind + shadcn/ui + Monaco + ECharts │
│  - Static SPA + Edge Caching + Preview Deployments (vercel.json)        │
│  - Connects via HTTPS REST (VITE_API_URL) & WSS (VITE_WS_URL)           │
└───────────────────────────────┬─────────────────────┬───────────────────┘
                                │ HTTPS / WSS         │ OAuth Callback
                                ▼                     ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                    CORE API GATEWAY (Container / Cloud Run / Railway)   │
│  Java 21 + Spring Boot 3.4 + Spring Security + JPA + WebSocket          │
│  - Auth (BCrypt, JWT, Refresh Token Rotation, Rate Limiting)            │
│  - GitHub OAuth & REST/Webhook Integration                              │
│  - Repository Lifecycle, File Tree, Findings, Fixes, PRs, Analytics     │
│  - Real-time Event Bus (Redis Pub/Sub -> WebSocket / SSE)               │
└───────────┬──────────────────────────┬──────────────────┬───────────────┘
            │                          │                  │
            ▼                          ▼                  ▼
┌───────────────────────┐  ┌──────────────────────┐  ┌────────────────────┐
│  PostgreSQL 16        │  │  Redis 7             │  │  AI ENGINE         │
│  + pgvector           │  │  - Session/RateLimit │  │  Python 3.12       │
│  - 22 Normalized      │  │  - Task Queue/Cache  │  │  FastAPI+LangGraph │
│    Tables (Flyway)    │  │  - Pub/Sub Events    │  │  - 12 Agents       │
│  - Vector Embeddings  │  └──────────────────────┘  │  - Tree-sitter AST │
└───────────────────────┘                            │  - Semgrep/Bandit  │
                                                     │  - RAG Retrieval   │
                                                     └─────────┬──────────┘
                                                               │
                                                               ▼
                                                     ┌────────────────────┐
                                                     │  ISOLATED SANDBOX  │
                                                     │  Ephemeral Docker  │
                                                     │  - --network=none  │
                                                     │  - CPU/RAM/Timeout │
                                                     │  - Non-root user   │
                                                     └────────────────────┘
```

### Why This Split Works Best for Vercel
1. **Vercel Hosts the Frontend**: Zero-config Vite builds, global CDN, instant preview URLs per PR, and `vercel.json` SPA routing (`/(.*) -> /index.html`).
2. **Backend & AI Services Run in Containers**: Java 21 Spring Boot, Python LangGraph, PostgreSQL (`pgvector`), Redis, and ephemeral Docker test sandboxes require persistent processes, TCP/WebSocket connections, and container isolation that exceed serverless function timeouts.
3. **CORS & Environment Configuration**: Spring Boot reads `CORS_ALLOWED_ORIGINS` (including `*.vercel.app` and custom domains). The Vercel project configures `VITE_API_URL` and `VITE_WS_URL`.

---

## 2. Technology Stack & Version Choices

| Layer | Technology | Version | Rationale |
|-------|-----------|---------|-----------|
| Frontend | React + TypeScript | 18.3 / 5.6 | Stable ecosystem compatibility with Monaco & ECharts |
| Build Tool | Vite | 6.0 | Fast HMR, native ESM, optimal Vercel bundle |
| Styling/UI | Tailwind CSS + shadcn/ui | 3.4 | Enterprise dark theme, accessible primitives |
| Editor | `@monaco-editor/react` | 4.6 | VS Code-grade code viewer & diff editor |
| Charts | Apache ECharts (`echarts`) | 5.5 | High-performance interactive telemetry charts |
| State/Data | Zustand + TanStack Query | 5.0 / 5.60 | Clean client state + server cache invalidation |
| Backend | Java 21 + Spring Boot | 21 LTS / 3.4.1 | Virtual threads, mature Spring Security & JPA |
| Migrations | Flyway | 10.x | Deterministic versioned PostgreSQL DDL |
| AI Service | Python + FastAPI + LangGraph | 3.12+ / 0.115 / 0.2 | Structured stateful multi-agent orchestration |
| AST/Search | Tree-sitter + pgvector | 0.23 / 0.8.0 | Multi-language AST parsing & vector similarity |
| Database | PostgreSQL + pgvector | 16 | Unified relational + vector storage |
| Cache/Bus | Redis | 7.4 | Rate limiting, caching, real-time pub/sub |

---

## 3. Multi-Agent System Architecture

A central **LangGraph Orchestrator** coordinates **12 specialized agents**:
1. **Repository Intelligence Agent** — language/framework detection, AST indexing, dependency mapping.
2. **Code Review Agent** — maintainability, naming, SOLID/design patterns, diff reviews.
3. **Bug Detection Agent** — control-flow, nullability, race conditions, logic defects.
4. **Security Analysis Agent** — SQLi, XSS, secrets, auth flaws, Semgrep + AST taint checks.
5. **AI Code Fix Agent** — root-cause synthesis, minimal unified diff generation, before/after verification.
6. **Automated Testing Agent** — JUnit 5, Mockito, Pytest, Jest, Vitest, Playwright test generation.
7. **Documentation Agent** — README, API docs, architecture summaries, inline docstrings.
8. **Pull Request Agent** — branch diff analysis, review summaries, draft PR preparation.
9. **Performance Optimization Agent** — N+1 queries, algorithmic complexity, memory hotspots.
10. **Architecture Analysis Agent** — module coupling, circular dependencies, layer violations.
11. **Dependency Management Agent** — outdated/vulnerable packages, license & transitive risk.
12. **Test Coverage Analysis Agent** — uncovered branches, critical path gaps, test prioritization.

Agents communicate via typed `AgentMessage` payloads, log every step to `agent_logs`, support pause/cancel/retry, and enforce **human approval checkpoints** before modifying branches or publishing to GitHub.

---

## 4. Security & Sandbox Isolation Boundary

- **Never execute untrusted repo code on the host.**
- Test execution and static analysis of untrusted repositories run inside ephemeral Docker containers with:
  - `--network=none`
  - `--read-only` root filesystem + size-limited `/tmp`
  - `--cpus=1.0`, `--memory=512m`, `--pids-limit=128`
  - `--cap-drop=ALL`, `--security-opt=no-new-privileges`
  - Strict execution timeout (default 60s) and automatic container removal.
- Prompt injection mitigation: repository source code is wrapped in explicit untrusted-data delimiters and validated against strict Pydantic output schemas before any downstream action.
