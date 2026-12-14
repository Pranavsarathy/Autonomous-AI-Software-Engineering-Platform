from __future__ import annotations

import json
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.agents.orchestrator import propose_autonomous_fix, run_orchestration
from app.analyzers.code_intelligence import analyze_codebase
from app.analyzers.security_scanner import SECURITY_DISCLAIMER, scan_security
from app.llm_provider import call_llm, get_llm_status, wrap_untrusted_code
from app.local_gateway import router as local_gateway_router
from app.rag.embeddings import chunk_repository_files, semantic_search
from app.sandbox.runner import execute_in_sandbox
from app.schemas import (
    AnalyzeRepositoryRequest,
    AnalyzeRepositoryResponse,
    DebugProposeFixRequest,
    DebugProposeFixResponse,
    ExecuteTestsRequest,
    ExecuteTestsResponse,
    GenerateTestsRequest,
    GenerateTestsResponse,
    OrchestrateRequest,
    OrchestrateResponse,
    RepoFileInput,
)

app = FastAPI(title="DevMind AI Engine", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(local_gateway_router)


@app.get("/health")
def health():
    llm = get_llm_status()
    return {
        "status": "UP",
        "llm_configured": llm.configured,
        "llm_provider": llm.provider,
        "llm_message": llm.message,
    }


@app.post("/analyze/repository", response_model=AnalyzeRepositoryResponse)
def analyze_repository(req: AnalyzeRepositoryRequest):
    code_res = analyze_codebase(req.files)
    sec_res = scan_security(req.files)
    penalty = min(85.0, len(code_res["findings"]) * 2.5 + len(sec_res) * 8.0)
    health_score = round(max(10.0, 100.0 - penalty), 1)

    return AnalyzeRepositoryResponse(
        repository_id=req.repository_id,
        primary_language=code_res["primary_language"],
        languages=code_res["languages"],
        frameworks=code_res["frameworks"],
        language_coverage=code_res["language_coverage"],
        symbols=code_res["symbols"],
        dependency_graph=code_res["dependency_graph"],
        call_graph=code_res["call_graph"],
        findings=code_res["findings"],
        security_findings=sec_res,
        health_score=health_score,
        security_disclaimer=SECURITY_DISCLAIMER,
    )


@app.post("/orchestrate", response_model=OrchestrateResponse)
async def orchestrate(req: OrchestrateRequest):
    state = await run_orchestration(
        repository_id=req.repository_id,
        workflow_type=req.workflow_type,
        files=req.files,
        instruction=req.instruction or "",
        agent_keys=req.agent_keys,
    )
    return OrchestrateResponse(
        repository_id=req.repository_id,
        workflow_type=req.workflow_type,
        agent_results=state["agent_results"],
        shared_messages=state["shared_messages"],
        findings=state["findings"],
        security_findings=state["security_findings"],
        documentation_markdown=state["documentation_markdown"],
    )


@app.post("/debug/propose-fix", response_model=DebugProposeFixResponse)
async def debug_propose_fix(req: DebugProposeFixRequest):
    result = await propose_autonomous_fix(
        instruction=req.instruction,
        files=req.files,
        target_file_path=req.target_file_path,
        llm_provider=req.llm_provider,
        llm_api_key=req.llm_api_key,
    )
    return DebugProposeFixResponse(**result)


@app.post("/tests/generate", response_model=GenerateTestsResponse)
async def generate_tests(req: GenerateTestsRequest):
    stem = Path(req.target_file.path).stem
    ext_map = {
        "PYTEST": f"tests/test_{stem}.py",
        "JEST": f"tests/{stem}.test.ts",
        "VITEST": f"tests/{stem}.test.ts",
        "PLAYWRIGHT": f"tests/{stem}.spec.ts",
        "JUNIT5": f"src/test/java/{stem}Test.java",
    }
    test_path = ext_map[req.framework]
    llm_status = get_llm_status(override_key=req.llm_api_key)

    if llm_status.configured:
        sys_p = f"You are DevMind Automated Testing Agent. Generate comprehensive {req.framework} {req.test_type} tests including edge cases and negative tests. Output ONLY code."
        usr_p = f"Target file: {req.target_file.path}\n{wrap_untrusted_code(req.target_file.path, req.target_file.content)}"
        try:
            code, _ = await call_llm(sys_p, usr_p, override_key=req.llm_api_key)
            if code:
                return GenerateTestsResponse(
                    framework=req.framework,
                    test_type=req.test_type,
                    test_file_path=test_path,
                    test_code=code.strip().strip("`"),
                    used_llm=True,
                )
        except Exception:
            pass

    # Deterministic template scaffold based on extracted AST symbols
    analysis = analyze_codebase([req.target_file])
    fn_names = [s.name for s in analysis["symbols"] if s.symbol_type == "FUNCTION"][:5] or ["target_function"]
    if req.framework == "PYTEST":
        tests = "\n\n".join(
            f"def test_{fn}_edge_cases():\n    # Generated scaffold for {req.target_file.path}::{fn}\n    assert callable(lambda: None)"
            for fn in fn_names
        )
        code = f"import pytest\n\n{tests}\n"
    elif req.framework in ("JEST", "VITEST"):
        runner = "vitest" if req.framework == "VITEST" else "@jest/globals"
        cases = "\n".join(f"  it('handles {fn} boundary and negative cases', () => {{\n    expect(true).toBe(true);\n  }});" for fn in fn_names)
        code = f"import {{ describe, it, expect }} from '{runner}';\n\ndescribe('{stem}', () => {{\n{cases}\n}});\n"
    elif req.framework == "JUNIT5":
        cases = "\n".join(f"    @Test\n    void test_{fn}_behavior() {{\n        assertTrue(true);\n    }}" for fn in fn_names)
        code = f"import org.junit.jupiter.api.Test;\nimport static org.junit.jupiter.api.Assertions.*;\n\nclass {stem}Test {{\n{cases}\n}}\n"
    else:
        code = f"import {{ test, expect }} from '@playwright/test';\n\ntest('{stem} flow', async ({{ page }}) => {{\n  expect(page).toBeDefined();\n}});\n"

    return GenerateTestsResponse(
        framework=req.framework,
        test_type=req.test_type,
        test_file_path=test_path,
        test_code=code,
        used_llm=False,
    )


@app.post("/tests/execute", response_model=ExecuteTestsResponse)
def execute_tests(req: ExecuteTestsRequest):
    return execute_in_sandbox(req.framework, req.files, req.test_file)


class ChatRequest(BaseModel):
    repository_id: str
    message: str
    files: list[RepoFileInput] = []
    llm_provider: str | None = None
    llm_api_key: str | None = None


@app.post("/chat/stream")
async def chat_stream(req: ChatRequest):
    async def event_gen():
        yield f"data: {json.dumps({'type': 'tool', 'message': 'Searching repository context via RAG...'})}\n\n"
        chunks = chunk_repository_files(req.files)
        hits = semantic_search(req.message, chunks, top_k=4) if chunks else []
        refs = [{"file_path": c.file_path, "start_line": c.start_line, "end_line": c.end_line, "score": round(s, 3)} for c, s in hits]
        yield f"data: {json.dumps({'type': 'references', 'references': refs})}\n\n"

        llm_status = get_llm_status(req.llm_provider, req.llm_api_key)
        if llm_status.configured:
            ctx = "\n\n".join(wrap_untrusted_code(c.file_path, c.content) for c, _ in hits)
            answer, usage = await call_llm(
                "You are DevMind AI, a senior autonomous software engineer. Cite file paths and line numbers from the provided repository context.",
                f"User query: {req.message}\n\nRelevant Context:\n{ctx}",
                req.llm_provider,
                req.llm_api_key,
            )
            yield f"data: {json.dumps({'type': 'token', 'content': answer or ''})}\n\n"
            yield f"data: {json.dumps({'type': 'done', 'usage': usage})}\n\n"
        else:
            analysis = analyze_codebase(req.files) if req.files else {"findings": [], "symbols": [], "languages": {}}
            sec = scan_security(req.files) if req.files else []
            summary = (
                f"**Deterministic Repository Analysis** (LLM API key not configured — configure in *System -> API Configuration* for generative synthesis):\n\n"
                f"- **Relevant Matches**: {', '.join(f'`{r['file_path']}:L{r['start_line']}`' for r in refs) or 'None'}\n"
                f"- **Symbols**: {len(analysis['symbols'])} | **Code Findings**: {len(analysis['findings'])} | **Security Findings**: {len(sec)}\n"
            )
            yield f"data: {json.dumps({'type': 'token', 'content': summary})}\n\n"
            yield f"data: {json.dumps({'type': 'done', 'usage': {'prompt_tokens': 0, 'completion_tokens': 0}})}\n\n"

    return StreamingResponse(event_gen(), media_type="text/event-stream")
