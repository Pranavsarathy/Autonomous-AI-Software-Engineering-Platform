from __future__ import annotations

from enum import Enum
from typing import Any, Literal
from pydantic import BaseModel, Field


class Severity(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    INFO = "INFO"


class FindingCategory(str, Enum):
    BUG = "BUG"
    SMELL = "SMELL"
    PERFORMANCE = "PERFORMANCE"
    ARCHITECTURE = "ARCHITECTURE"
    DUPLICATE = "DUPLICATE"
    DEAD_CODE = "DEAD_CODE"


class SourceType(str, Enum):
    DETERMINISTIC = "DETERMINISTIC"
    AI_SUGGESTION = "AI_SUGGESTION"


class RepoFileInput(BaseModel):
    path: str = Field(..., min_length=1, max_length=1024)
    content: str = Field(default="")
    language: str | None = None


class AnalyzeRepositoryRequest(BaseModel):
    repository_id: str
    files: list[RepoFileInput] = Field(..., min_length=1)


class CodeFindingOut(BaseModel):
    category: FindingCategory
    source_type: SourceType
    severity: Severity
    title: str
    description: str
    file_path: str
    start_line: int = Field(ge=1)
    end_line: int = Field(ge=1)
    evidence_snippet: str = ""
    suggested_fix: str = ""


class SecurityFindingOut(BaseModel):
    rule_id: str
    cwe_id: str
    vulnerability_type: str
    severity: Severity
    file_path: str
    line_number: int = Field(ge=1)
    evidence: str
    risk_explanation: str
    remediation: str
    verification_status: Literal["UNVERIFIED", "CONFIRMED", "FALSE_POSITIVE", "FIXED"] = "UNVERIFIED"


class SymbolOut(BaseModel):
    name: str
    symbol_type: Literal["FUNCTION", "CLASS", "METHOD", "INTERFACE", "MODULE"]
    file_path: str
    start_line: int
    end_line: int
    complexity: int = 1


class LanguageCoverageOut(BaseModel):
    language: str
    file_count: int
    ast_supported: bool
    complexity_supported: bool
    security_supported: bool


class AnalyzeRepositoryResponse(BaseModel):
    repository_id: str
    primary_language: str | None
    languages: dict[str, int]
    frameworks: list[str]
    language_coverage: list[LanguageCoverageOut]
    symbols: list[SymbolOut]
    dependency_graph: dict[str, list[str]]
    call_graph: dict[str, list[str]]
    findings: list[CodeFindingOut]
    security_findings: list[SecurityFindingOut]
    health_score: float
    security_disclaimer: str


class DebugProposeFixRequest(BaseModel):
    repository_id: str
    instruction: str = Field(..., min_length=3, max_length=2000)
    files: list[RepoFileInput]
    target_file_path: str | None = None
    llm_api_key: str | None = None
    llm_provider: str | None = None


class DebugProposeFixResponse(BaseModel):
    root_cause: str
    file_path: str
    original_code: str
    proposed_code: str
    unified_diff: str
    explanation: str
    used_llm: bool
    llm_configured: bool


class GenerateTestsRequest(BaseModel):
    repository_id: str
    framework: Literal["JUNIT5", "PYTEST", "JEST", "VITEST", "PLAYWRIGHT"]
    test_type: Literal["UNIT", "INTEGRATION", "REGRESSION", "E2E"] = "UNIT"
    target_file: RepoFileInput
    llm_api_key: str | None = None


class GenerateTestsResponse(BaseModel):
    framework: str
    test_type: str
    test_file_path: str
    test_code: str
    used_llm: bool


class ExecuteTestsRequest(BaseModel):
    repository_id: str
    framework: Literal["JUNIT5", "PYTEST", "JEST", "VITEST", "PLAYWRIGHT"]
    files: list[RepoFileInput]
    test_file: RepoFileInput


class ExecuteTestsResponse(BaseModel):
    status: Literal["PASSED", "FAILED", "TIMEOUT", "ERROR", "SANDBOX_UNAVAILABLE"]
    total_tests: int
    passed_tests: int
    failed_tests: int
    skipped_tests: int
    coverage_pct: float
    duration_ms: int
    stdout_log: str
    error_details: str | None = None
    sandbox_container_id: str | None = None


class OrchestrateRequest(BaseModel):
    repository_id: str
    workflow_type: Literal["FULL_ANALYSIS", "SECURITY_AUDIT", "CODE_REVIEW", "DEBUG_AND_FIX", "GENERATE_DOCS"]
    files: list[RepoFileInput]
    instruction: str | None = None
    agent_keys: list[str] | None = None


class AgentExecutionResult(BaseModel):
    agent_key: str
    status: Literal["COMPLETED", "FAILED", "CANCELLED"]
    duration_ms: int
    summary: str
    findings_count: int = 0
    messages_sent: list[dict[str, Any]] = Field(default_factory=list)


class OrchestrateResponse(BaseModel):
    repository_id: str
    workflow_type: str
    agent_results: list[AgentExecutionResult]
    shared_messages: list[dict[str, Any]]
    findings: list[CodeFindingOut]
    security_findings: list[SecurityFindingOut]
    documentation_markdown: str | None = None
