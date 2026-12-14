# DEVMIND AI — Autonomous AI Software Engineering Platform

Enterprise-grade multi-agent software engineering platform for repository intelligence, deterministic & AI code review, static security scanning, autonomous debugging with unified diffs, sandboxed test generation & execution, and GitHub automation.

## Architecture & Hosting (Vercel + Containerized Services)

- **Frontend (`frontend/`)**: React 18, TypeScript, Vite, Tailwind CSS, shadcn/ui, Monaco Editor, Apache ECharts, Zustand, TanStack Query, Framer Motion — **Hosted on Vercel**.
- **Backend (`backend/`)**: Java 21, Spring Boot 3.4, Spring Security (BCrypt + JWT + Refresh Token Rotation), Spring Data JPA, Flyway, WebSocket — **Containerized (Railway / Render / Fly.io / Cloud Run)**.
- **AI Engine (`ai-engine/`)**: Python 3.12, FastAPI, LangGraph (12 Specialized Agents), Tree-sitter AST, Static Security Scanner, RAG + pgvector, Docker Sandbox Runner — **Containerized**.
- **Data Layer**: PostgreSQL 16 (`pgvector`) + Redis 7.

## Quick Start (Local Development on Windows / macOS / Linux)

### 1. Environment Configuration
```bash
cp .env.example .env
# Edit .env with your secrets (JWT_SECRET, APP_ENCRYPTION_KEY, optional OPENAI_API_KEY / GEMINI_API_KEY / GITHUB_CLIENT_ID)
```

### 2. Start Full Stack with Docker Compose
```bash
docker compose up --build
```
- Frontend: `http://localhost:5173`
- Spring Boot API: `http://localhost:8080`
- Python AI Engine: `http://localhost:8000`

### 3. Deploy Frontend to Vercel
1. Connect `frontend/` as the Root Directory in Vercel (or run `vercel` from `frontend/`).
2. Set Environment Variables in Vercel:
   - `VITE_API_URL=https://your-backend-domain.com`
   - `VITE_WS_URL=wss://your-backend-domain.com/ws`
3. Deploy — `frontend/vercel.json` handles SPA routing and security headers automatically.

## Documentation
- [Architecture](ARCHITECTURE.md)
- [Implementation Plan](IMPLEMENTATION_PLAN.md)
- [Database Schema](DATABASE_SCHEMA.md)
- [API Specification](API_SPECIFICATION.md)
- [Security](SECURITY.md)
- [Testing Strategy](TESTING_STRATEGY.md)
