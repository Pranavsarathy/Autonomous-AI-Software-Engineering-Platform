-- ==================================================
-- DEVMIND AI — Flyway V2: Seed 12 Specialized Agents
-- ==================================================

INSERT INTO agents (agent_key, name, description, capabilities_json, status) VALUES
('repo-intelligence', 'Repository Intelligence Agent', 'Detects languages, frameworks, dependencies, AST symbols, and builds RAG embeddings.', '["language_detection","framework_detection","ast_indexing","dependency_graph","rag_embeddings"]', 'IDLE'),
('code-review', 'Code Review Agent', 'Evaluates maintainability, naming conventions, code smells, and produces structured review reports.', '["naming_analysis","code_smells","solid_principles","diff_review"]', 'IDLE'),
('bug-detection', 'Bug Detection Agent', 'Identifies logic defects, null dereferences, unhandled edge cases, and concurrency hazards.', '["logic_analysis","null_safety","control_flow","dead_code"]', 'IDLE'),
('security-analysis', 'Security Analysis Agent', 'Scans for SQLi, XSS, hardcoded secrets, auth flaws, unsafe deserialization, and CVEs.', '["sqli_detection","xss_detection","secret_scan","auth_audit","dependency_cve"]', 'IDLE'),
('code-fix', 'AI Code Fix Agent', 'Diagnoses root causes, generates minimal unified diffs, and prepares isolated branch patches.', '["root_cause_analysis","unified_diff","patch_synthesis","rollback"]', 'IDLE'),
('automated-testing', 'Automated Testing Agent', 'Generates JUnit 5, Mockito, Pytest, Jest, Vitest, and Playwright test suites.', '["unit_tests","integration_tests","regression_tests","edge_cases"]', 'IDLE'),
('documentation', 'Documentation Agent', 'Generates READMEs, architecture docs, API specs, and module documentation.', '["readme_gen","api_docs","architecture_docs","docstrings"]', 'IDLE'),
('pull-request', 'Pull Request Agent', 'Analyzes branch diffs, writes review summaries, and prepares draft PRs with approval gates.', '["pr_summary","diff_analysis","draft_pr","review_comments"]', 'IDLE'),
('performance-optimization', 'Performance Optimization Agent', 'Detects N+1 queries, algorithmic bottlenecks, memory leaks, and hot-path inefficiencies.', '["complexity_hotspots","n_plus_one","memory_analysis","query_tuning"]', 'IDLE'),
('architecture-analysis', 'Architecture Analysis Agent', 'Maps module boundaries, detects circular dependencies, and evaluates coupling/cohesion.', '["module_map","circular_deps","layer_violations","call_graph"]', 'IDLE'),
('dependency-management', 'Dependency Management Agent', 'Audits package manifests for outdated, deprecated, or vulnerable transitive dependencies.', '["manifest_audit","outdated_check","license_check","cve_matching"]', 'IDLE'),
('test-coverage', 'Test Coverage Analysis Agent', 'Identifies untested critical paths, branch coverage gaps, and prioritizes regression targets.', '["coverage_gaps","branch_analysis","risk_prioritization"]', 'IDLE')
ON CONFLICT (agent_key) DO NOTHING;
