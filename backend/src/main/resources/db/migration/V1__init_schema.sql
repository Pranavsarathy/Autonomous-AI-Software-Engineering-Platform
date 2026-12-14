-- ==================================================
-- DEVMIND AI — Flyway V1: Complete Normalized Schema
-- PostgreSQL 16 + pgvector
-- ==================================================

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS vector;

-- 1. users
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    email VARCHAR(255) NOT NULL UNIQUE,
    username VARCHAR(100) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(255),
    role VARCHAR(32) NOT NULL DEFAULT 'USER',
    avatar_url TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. sessions (refresh token rotation)
CREATE TABLE sessions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    refresh_token_hash VARCHAR(128) NOT NULL UNIQUE,
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    ip_address VARCHAR(64),
    user_agent TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_sessions_user_id ON sessions(user_id);

-- 3. github_accounts
CREATE TABLE github_accounts (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    github_user_id BIGINT,
    github_username VARCHAR(128) NOT NULL,
    access_token_encrypted TEXT NOT NULL,
    scopes TEXT,
    token_expires_at TIMESTAMPTZ,
    connected_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 4. repositories
CREATE TABLE repositories (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    full_name VARCHAR(255) NOT NULL,
    source_type VARCHAR(32) NOT NULL, -- GITHUB, ZIP, LOCAL
    github_repo_id BIGINT,
    default_branch VARCHAR(128) NOT NULL DEFAULT 'main',
    clone_url TEXT,
    is_private BOOLEAN NOT NULL DEFAULT FALSE,
    primary_language VARCHAR(64),
    frameworks_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    health_score DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    index_status VARCHAR(32) NOT NULL DEFAULT 'PENDING',
    last_indexed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_repositories_user_id ON repositories(user_id);

-- 5. repository_files
CREATE TABLE repository_files (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    repository_id UUID NOT NULL REFERENCES repositories(id) ON DELETE CASCADE,
    file_path VARCHAR(1024) NOT NULL,
    language VARCHAR(64),
    size_bytes BIGINT NOT NULL DEFAULT 0,
    line_count INTEGER NOT NULL DEFAULT 0,
    content_hash VARCHAR(128) NOT NULL,
    content TEXT,
    complexity_score DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    analysis_status VARCHAR(32) NOT NULL DEFAULT 'PENDING',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (repository_id, file_path)
);
CREATE INDEX idx_repo_files_repo_id ON repository_files(repository_id);

-- 6. repository_index
CREATE TABLE repository_index (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    repository_id UUID NOT NULL REFERENCES repositories(id) ON DELETE CASCADE,
    commit_sha VARCHAR(64),
    total_files INTEGER NOT NULL DEFAULT 0,
    indexed_files INTEGER NOT NULL DEFAULT 0,
    total_chunks INTEGER NOT NULL DEFAULT 0,
    languages_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    dependency_graph_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    status VARCHAR(32) NOT NULL DEFAULT 'PENDING',
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ,
    error_message TEXT
);
CREATE INDEX idx_repo_index_repo_id ON repository_index(repository_id);

-- 7. code_chunks
CREATE TABLE code_chunks (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    repository_id UUID NOT NULL REFERENCES repositories(id) ON DELETE CASCADE,
    file_id UUID NOT NULL REFERENCES repository_files(id) ON DELETE CASCADE,
    symbol_name VARCHAR(255),
    symbol_type VARCHAR(32) NOT NULL DEFAULT 'BLOCK',
    start_line INTEGER NOT NULL,
    end_line INTEGER NOT NULL,
    content TEXT NOT NULL,
    token_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_code_chunks_repo_id ON code_chunks(repository_id);
CREATE INDEX idx_code_chunks_symbol ON code_chunks(repository_id, symbol_name);

-- 8. code_embeddings
CREATE TABLE code_embeddings (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    chunk_id UUID NOT NULL UNIQUE REFERENCES code_chunks(id) ON DELETE CASCADE,
    repository_id UUID NOT NULL REFERENCES repositories(id) ON DELETE CASCADE,
    embedding VECTOR(384) NOT NULL,
    model_name VARCHAR(128) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_code_embeddings_repo_id ON code_embeddings(repository_id);

-- 9. agents
CREATE TABLE agents (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    agent_key VARCHAR(64) NOT NULL UNIQUE,
    name VARCHAR(128) NOT NULL,
    description TEXT NOT NULL,
    capabilities_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    status VARCHAR(32) NOT NULL DEFAULT 'IDLE',
    total_runs BIGINT NOT NULL DEFAULT 0,
    successful_runs BIGINT NOT NULL DEFAULT 0,
    avg_duration_ms BIGINT NOT NULL DEFAULT 0,
    last_run_at TIMESTAMPTZ
);

-- 10. agent_tasks
CREATE TABLE agent_tasks (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    repository_id UUID REFERENCES repositories(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    agent_id UUID NOT NULL REFERENCES agents(id) ON DELETE CASCADE,
    parent_task_id UUID REFERENCES agent_tasks(id) ON DELETE SET NULL,
    task_type VARCHAR(64) NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'QUEUED',
    input_payload_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    output_payload_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    progress_pct INTEGER NOT NULL DEFAULT 0,
    retry_count INTEGER NOT NULL DEFAULT 0,
    error_message TEXT,
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_agent_tasks_user_repo ON agent_tasks(user_id, repository_id);
CREATE INDEX idx_agent_tasks_status ON agent_tasks(status);

-- 11. agent_logs
CREATE TABLE agent_logs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    task_id UUID NOT NULL REFERENCES agent_tasks(id) ON DELETE CASCADE,
    agent_id UUID NOT NULL REFERENCES agents(id) ON DELETE CASCADE,
    level VARCHAR(16) NOT NULL DEFAULT 'INFO',
    message TEXT NOT NULL,
    metadata_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_agent_logs_task_id ON agent_logs(task_id, created_at);

-- 12. code_reviews
CREATE TABLE code_reviews (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    repository_id UUID NOT NULL REFERENCES repositories(id) ON DELETE CASCADE,
    task_id UUID REFERENCES agent_tasks(id) ON DELETE SET NULL,
    title VARCHAR(255) NOT NULL,
    target_branch VARCHAR(128) NOT NULL,
    base_branch VARCHAR(128) NOT NULL,
    summary TEXT,
    overall_score DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    status VARCHAR(32) NOT NULL DEFAULT 'COMPLETED',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 13. code_findings
CREATE TABLE code_findings (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    repository_id UUID NOT NULL REFERENCES repositories(id) ON DELETE CASCADE,
    file_id UUID REFERENCES repository_files(id) ON DELETE CASCADE,
    task_id UUID REFERENCES agent_tasks(id) ON DELETE SET NULL,
    category VARCHAR(32) NOT NULL, -- BUG, SMELL, PERFORMANCE, ARCHITECTURE, DUPLICATE, DEAD_CODE
    source_type VARCHAR(32) NOT NULL, -- DETERMINISTIC, AI_SUGGESTION
    severity VARCHAR(16) NOT NULL, -- CRITICAL, HIGH, MEDIUM, LOW, INFO
    title VARCHAR(255) NOT NULL,
    description TEXT NOT NULL,
    file_path VARCHAR(1024) NOT NULL,
    start_line INTEGER NOT NULL DEFAULT 1,
    end_line INTEGER NOT NULL DEFAULT 1,
    evidence_snippet TEXT,
    suggested_fix TEXT,
    status VARCHAR(32) NOT NULL DEFAULT 'OPEN',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_code_findings_repo ON code_findings(repository_id, category, severity);

-- 14. security_findings
CREATE TABLE security_findings (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    repository_id UUID NOT NULL REFERENCES repositories(id) ON DELETE CASCADE,
    file_id UUID REFERENCES repository_files(id) ON DELETE CASCADE,
    task_id UUID REFERENCES agent_tasks(id) ON DELETE SET NULL,
    rule_id VARCHAR(128) NOT NULL,
    cwe_id VARCHAR(32),
    vulnerability_type VARCHAR(128) NOT NULL,
    severity VARCHAR(16) NOT NULL,
    file_path VARCHAR(1024) NOT NULL,
    line_number INTEGER NOT NULL DEFAULT 1,
    evidence TEXT NOT NULL,
    risk_explanation TEXT NOT NULL,
    remediation TEXT NOT NULL,
    verification_status VARCHAR(32) NOT NULL DEFAULT 'UNVERIFIED',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_security_findings_repo ON security_findings(repository_id, severity);

-- 15. generated_fixes
CREATE TABLE generated_fixes (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    repository_id UUID NOT NULL REFERENCES repositories(id) ON DELETE CASCADE,
    finding_id UUID REFERENCES code_findings(id) ON DELETE SET NULL,
    security_finding_id UUID REFERENCES security_findings(id) ON DELETE SET NULL,
    task_id UUID REFERENCES agent_tasks(id) ON DELETE SET NULL,
    prompt_instruction TEXT NOT NULL,
    root_cause TEXT NOT NULL,
    file_path VARCHAR(1024) NOT NULL,
    original_code TEXT NOT NULL,
    proposed_code TEXT NOT NULL,
    unified_diff TEXT NOT NULL,
    target_branch VARCHAR(128),
    status VARCHAR(32) NOT NULL DEFAULT 'PROPOSED',
    verification_summary TEXT,
    approved_by UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_generated_fixes_repo ON generated_fixes(repository_id, status);

-- 16. test_suites
CREATE TABLE test_suites (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    repository_id UUID NOT NULL REFERENCES repositories(id) ON DELETE CASCADE,
    fix_id UUID REFERENCES generated_fixes(id) ON DELETE SET NULL,
    framework VARCHAR(32) NOT NULL, -- JUNIT5, PYTEST, JEST, VITEST, PLAYWRIGHT
    test_type VARCHAR(32) NOT NULL, -- UNIT, INTEGRATION, REGRESSION, E2E
    file_path VARCHAR(1024) NOT NULL,
    test_code TEXT NOT NULL,
    target_file_path VARCHAR(1024),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 17. test_executions
CREATE TABLE test_executions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    repository_id UUID NOT NULL REFERENCES repositories(id) ON DELETE CASCADE,
    suite_id UUID NOT NULL REFERENCES test_suites(id) ON DELETE CASCADE,
    fix_id UUID REFERENCES generated_fixes(id) ON DELETE SET NULL,
    status VARCHAR(32) NOT NULL, -- QUEUED, RUNNING, PASSED, FAILED, TIMEOUT, ERROR
    total_tests INTEGER NOT NULL DEFAULT 0,
    passed_tests INTEGER NOT NULL DEFAULT 0,
    failed_tests INTEGER NOT NULL DEFAULT 0,
    skipped_tests INTEGER NOT NULL DEFAULT 0,
    coverage_pct DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    duration_ms BIGINT NOT NULL DEFAULT 0,
    stdout_log TEXT,
    error_details TEXT,
    sandbox_container_id VARCHAR(128),
    executed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_test_executions_repo ON test_executions(repository_id, executed_at DESC);

-- 18. pull_requests
CREATE TABLE pull_requests (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    repository_id UUID NOT NULL REFERENCES repositories(id) ON DELETE CASCADE,
    github_pr_number INTEGER,
    title VARCHAR(255) NOT NULL,
    description TEXT,
    head_branch VARCHAR(128) NOT NULL,
    base_branch VARCHAR(128) NOT NULL DEFAULT 'main',
    status VARCHAR(32) NOT NULL DEFAULT 'DRAFT',
    ai_review_summary TEXT,
    review_comments_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    github_url TEXT,
    created_by UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 19. documentation
CREATE TABLE documentation (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    repository_id UUID NOT NULL REFERENCES repositories(id) ON DELETE CASCADE,
    doc_type VARCHAR(32) NOT NULL, -- README, ARCHITECTURE, API, MODULE
    title VARCHAR(255) NOT NULL,
    content_markdown TEXT NOT NULL,
    file_path VARCHAR(1024),
    version INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 20. notifications
CREATE TABLE notifications (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    type VARCHAR(32) NOT NULL,
    title VARCHAR(255) NOT NULL,
    message TEXT NOT NULL,
    link_path VARCHAR(255),
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_notifications_user ON notifications(user_id, is_read, created_at DESC);

-- 21. audit_logs
CREATE TABLE audit_logs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    action VARCHAR(128) NOT NULL,
    resource_type VARCHAR(64) NOT NULL,
    resource_id VARCHAR(128),
    ip_address VARCHAR(64),
    details_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_audit_logs_user ON audit_logs(user_id, created_at DESC);

-- 22. usage_metrics
CREATE TABLE usage_metrics (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    repository_id UUID REFERENCES repositories(id) ON DELETE SET NULL,
    metric_type VARCHAR(64) NOT NULL,
    tokens_prompt INTEGER NOT NULL DEFAULT 0,
    tokens_completion INTEGER NOT NULL DEFAULT 0,
    duration_ms BIGINT NOT NULL DEFAULT 0,
    cost_estimate_usd DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_usage_metrics_user ON usage_metrics(user_id, recorded_at DESC);
