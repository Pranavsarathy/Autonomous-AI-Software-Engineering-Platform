# DEVMIND AI — Testing & Quality Assurance Strategy

## 1. Frontend (`frontend/`)
- **Type Checking**: `npx tsc --noEmit`
- **Linting**: `npm run lint` (ESLint)
- **Unit & Component Tests**: `npm run test` (Vitest + React Testing Library)
- **E2E Tests**: `npx playwright test` (Playwright)

## 2. Backend (`backend/`)
- **Unit Tests**: JUnit 5 + Mockito (AuthService, JwtService, RepositoryService, FixApprovalService, GitHubService)
- **Integration Tests**: Spring Boot Test (`@SpringBootTest` + MockMvc) verifying controller security, validation, and database persistence

## 3. AI Engine (`ai-engine/`)
- **Unit & Workflow Tests**: `pytest`
  - Deterministic AST / Complexity / Security Scanner tests
  - Multi-agent LangGraph orchestrator state transition tests
  - RAG chunking & retrieval tests
  - Prompt injection defense & Pydantic output schema validation tests

## 4. Infrastructure & Acceptance Verification
- Docker Compose build & container health checks (`/actuator/health`, `/health`)
- Flyway database migration verification
- Full 20-step End-to-End Acceptance Test verification
