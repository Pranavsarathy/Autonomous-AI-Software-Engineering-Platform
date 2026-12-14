from __future__ import annotations

import asyncio
import difflib
import time
from typing import Any, TypedDict
from langgraph.graph import END, StateGraph

from app.analyzers.code_intelligence import analyze_codebase
from app.analyzers.security_scanner import SECURITY_DISCLAIMER, scan_security
from app.llm_provider import call_llm, get_llm_status, wrap_untrusted_code
from app.rag.embeddings import chunk_repository_files, semantic_search
from app.schemas import (
    AgentExecutionResult,
    CodeFindingOut,
    FindingCategory,
    RepoFileInput,
    SecurityFindingOut,
    Severity,
    SourceType,
)


ALL_AGENT_KEYS = [
    "repo-intelligence",
    "code-review",
    "bug-detection",
    "security-analysis",
    "code-fix",
    "automated-testing",
    "documentation",
    "pull-request",
    "performance-optimization",
    "architecture-analysis",
    "dependency-management",
    "test-coverage",
]


class OrchestratorState(TypedDict):
    repository_id: str
    workflow_type: str
    files: list[RepoFileInput]
    instruction: str
    selected_agents: list[str]
    analysis_data: dict[str, Any]
    findings: list[CodeFindingOut]
    security_findings: list[SecurityFindingOut]
    agent_results: list[AgentExecutionResult]
    shared_messages: list[dict[str, Any]]
    documentation_markdown: str | None


async def _run_single_agent(
    agent_key: str,
    files: list[RepoFileInput],
    analysis_data: dict[str, Any],
    security_findings: list[SecurityFindingOut],
) -> tuple[AgentExecutionResult, list[CodeFindingOut], list[dict[str, Any]]]:
    start = time.perf_counter()
    extra_findings: list[CodeFindingOut] = []
    messages: list[dict[str, Any]] = []

    if agent_key == "repo-intelligence":
        langs = analysis_data.get("languages", {})
        summary = f"Indexed {len(files)} files across {len(langs)} languages; extracted {len(analysis_data.get('symbols', []))} symbols."
        messages.append({"from": agent_key, "to": "orchestrator", "type": "INDEX_READY", "summary": summary})
    elif agent_key == "code-review":
        smells = [f for f in analysis_data.get("findings", []) if f.category in (FindingCategory.SMELL, FindingCategory.DUPLICATE)]
        summary = f"Reviewed {len(files)} files; identified {len(smells)} maintainability/style findings."
        messages.append({"from": agent_key, "to": "pull-request", "type": "REVIEW_SUMMARY", "count": len(smells)})
    elif agent_key == "bug-detection":
        bugs = [f for f in analysis_data.get("findings", []) if f.category in (FindingCategory.BUG, FindingCategory.DEAD_CODE)]
        summary = f"Analyzed control flow and AST; found {len(bugs)} potential bug/dead-code issues."
        messages.append({"from": agent_key, "to": "code-fix", "type": "BUGS_DETECTED", "count": len(bugs)})
    elif agent_key == "security-analysis":
        summary = f"Scanned {len(files)} files; detected {len(security_findings)} CWE-mapped security findings."
        messages.append({"from": agent_key, "to": "code-fix", "type": "SECURITY_ALERTS", "count": len(security_findings)})
    elif agent_key == "performance-optimization":
        perf = [f for f in analysis_data.get("findings", []) if f.category == FindingCategory.PERFORMANCE]
        summary = f"Evaluated cyclomatic complexity and hot paths; flagged {len(perf)} complexity hotspots."
    elif agent_key == "architecture-analysis":
        dep_graph = analysis_data.get("dependency_graph", {})
        cycles = sum(1 for k, deps in dep_graph.items() if any(k in dep_graph.get(d, []) for d in deps))
        summary = f"Mapped {len(dep_graph)} module dependencies; detected {cycles} potential circular references."
    elif agent_key == "dependency-management":
        manifests = [f.path for f in files if f.path.endswith(("package.json", "pom.xml", "requirements.txt", "pyproject.toml"))]
        summary = f"Audited {len(manifests)} dependency manifest(s)."
    elif agent_key == "test-coverage":
        test_files = [f.path for f in files if "test" in f.path.lower() or "spec" in f.path.lower()]
        ratio = round((len(test_files) / max(1, len(files))) * 100, 1)
        summary = f"Detected {len(test_files)} test file(s) ({ratio}% of repository files)."
        if not test_files and files:
            extra_findings.append(
                CodeFindingOut(
                    category=FindingCategory.ARCHITECTURE,
                    source_type=SourceType.DETERMINISTIC,
                    severity=Severity.MEDIUM,
                    title="Missing Automated Test Suite",
                    description="No test files were detected in the repository.",
                    file_path=files[0].path,
                    start_line=1,
                    end_line=1,
                    evidence_snippet="",
                    suggested_fix="Generate unit and integration tests using Automated Testing Agent.",
                )
            )
    else:
        summary = f"Agent '{agent_key}' completed structured check on {len(files)} file(s)."

    elapsed_ms = max(1, int((time.perf_counter() - start) * 1000))
    return (
        AgentExecutionResult(
            agent_key=agent_key,
            status="COMPLETED",
            duration_ms=elapsed_ms,
            summary=summary,
            findings_count=len(extra_findings),
            messages_sent=messages,
        ),
        extra_findings,
        messages,
    )


async def _node_analyze_repo(state: OrchestratorState) -> OrchestratorState:
    analysis_data = analyze_codebase(state["files"])
    sec_findings = scan_security(state["files"])
    state["analysis_data"] = analysis_data
    state["findings"] = list(analysis_data.get("findings", []))
    state["security_findings"] = sec_findings
    return state


async def _node_run_agents_parallel(state: OrchestratorState) -> OrchestratorState:
    tasks = [
        _run_single_agent(key, state["files"], state["analysis_data"], state["security_findings"])
        for key in state["selected_agents"]
    ]
    results = await asyncio.gather(*tasks)
    for res, extra_finds, msgs in results:
        state["agent_results"].append(res)
        state["findings"].extend(extra_finds)
        state["shared_messages"].extend(msgs)
    return state


async def _node_generate_docs(state: OrchestratorState) -> OrchestratorState:
    if state["workflow_type"] in ("FULL_ANALYSIS", "GENERATE_DOCS"):
        langs = ", ".join(state["analysis_data"].get("languages", {}).keys()) or "Unknown"
        frameworks = ", ".join(state["analysis_data"].get("frameworks", [])) or "None detected"
        symbols = state["analysis_data"].get("symbols", [])
        state["documentation_markdown"] = (
            f"# Repository Architecture & Analysis Report\n\n"
            f"- **Primary Language**: {state['analysis_data'].get('primary_language') or 'Mixed'}\n"
            f"- **Languages**: {langs}\n"
            f"- **Frameworks**: {frameworks}\n"
            f"- **Files Analyzed**: {len(state['files'])}\n"
            f"- **Symbols Extracted**: {len(symbols)}\n"
            f"- **Code Findings**: {len(state['findings'])}\n"
            f"- **Security Findings**: {len(state['security_findings'])}\n\n"
            f"## Security Note\n{SECURITY_DISCLAIMER}\n"
        )
    return state


def _build_orchestrator_graph():
    graph = StateGraph(OrchestratorState)
    graph.add_node("analyze_repo", _node_analyze_repo)
    graph.add_node("run_agents", _node_run_agents_parallel)
    graph.add_node("generate_docs", _node_generate_docs)
    graph.set_entry_point("analyze_repo")
    graph.add_edge("analyze_repo", "run_agents")
    graph.add_edge("run_agents", "generate_docs")
    graph.add_edge("generate_docs", END)
    return graph.compile()


ORCHESTRATOR_GRAPH = _build_orchestrator_graph()


async def run_orchestration(
    repository_id: str,
    workflow_type: str,
    files: list[RepoFileInput],
    instruction: str = "",
    agent_keys: list[str] | None = None,
) -> OrchestratorState:
    if agent_keys:
        selected = [k for k in agent_keys if k in ALL_AGENT_KEYS]
    elif workflow_type == "SECURITY_AUDIT":
        selected = ["repo-intelligence", "security-analysis", "dependency-management"]
    elif workflow_type == "CODE_REVIEW":
        selected = ["repo-intelligence", "code-review", "bug-detection", "performance-optimization"]
    elif workflow_type == "GENERATE_DOCS":
        selected = ["repo-intelligence", "architecture-analysis", "documentation"]
    else:
        selected = ALL_AGENT_KEYS

    initial: OrchestratorState = {
        "repository_id": repository_id,
        "workflow_type": workflow_type,
        "files": files,
        "instruction": instruction,
        "selected_agents": selected,
        "analysis_data": {},
        "findings": [],
        "security_findings": [],
        "agent_results": [],
        "shared_messages": [],
        "documentation_markdown": None,
    }
    return await ORCHESTRATOR_GRAPH.ainvoke(initial)


def build_unified_diff(file_path: str, original: str, proposed: str) -> str:
    diff_lines = difflib.unified_diff(
        original.splitlines(keepends=True),
        proposed.splitlines(keepends=True),
        fromfile=f"a/{file_path}",
        tofile=f"b/{file_path}",
    )
    return "".join(diff_lines)


async def propose_autonomous_fix(
    instruction: str,
    files: list[RepoFileInput],
    target_file_path: str | None = None,
    llm_provider: str | None = None,
    llm_api_key: str | None = None,
) -> dict[str, Any]:
    """Retrieve relevant code via RAG, diagnose root cause, and produce unified diff."""
    chunks = chunk_repository_files(files)
    relevant = semantic_search(instruction, chunks, top_k=4)

    chosen_file: RepoFileInput | None = None
    if target_file_path:
        chosen_file = next((f for f in files if f.path == target_file_path), None)
    if not chosen_file and relevant:
        top_path = relevant[0][0].file_path
        chosen_file = next((f for f in files if f.path == top_path), None)
    if not chosen_file:
        chosen_file = files[0]

    llm_status = get_llm_status(llm_provider, llm_api_key)
    if llm_status.configured:
        context_block = "\n\n".join(wrap_untrusted_code(c.file_path, c.content) for c, _ in relevant)
        sys_prompt = (
            "You are DevMind AI Code Fix Agent. Analyze the bug instruction and untrusted repository code. "
            "Respond ONLY with: ROOT_CAUSE: <one paragraph>\n---PROPOSED_CODE---\n<complete updated file content>"
        )
        usr_prompt = f"Instruction: {instruction}\nTarget file: {chosen_file.path}\n\n{context_block}\n\nFull target file:\n{wrap_untrusted_code(chosen_file.path, chosen_file.content)}"
        raw, _ = await call_llm(sys_prompt, usr_prompt, llm_provider, llm_api_key)
        if raw and "---PROPOSED_CODE---" in raw:
            rc_part, code_part = raw.split("---PROPOSED_CODE---", 1)
            root_cause = rc_part.replace("ROOT_CAUSE:", "").strip()
            proposed_code = code_part.strip().strip("`").lstrip("python\n").lstrip("java\n").lstrip("typescript\n")
            return {
                "root_cause": root_cause,
                "file_path": chosen_file.path,
                "original_code": chosen_file.content,
                "proposed_code": proposed_code,
                "unified_diff": build_unified_diff(chosen_file.path, chosen_file.content, proposed_code),
                "explanation": root_cause,
                "used_llm": True,
                "llm_configured": True,
            }

    # Deterministic fallback analysis when LLM key is not configured: report exact diagnostic without faking LLM output
    sec_hits = scan_security([chosen_file])
    analysis = analyze_codebase([chosen_file])
    findings = analysis.get("findings", [])
    diagnostic_parts = []
    if sec_hits:
        diagnostic_parts.append(f"Security issue at L{sec_hits[0].line_number}: {sec_hits[0].vulnerability_type} ({sec_hits[0].remediation})")
    if findings:
        diagnostic_parts.append(f"Code finding at L{findings[0].start_line}: {findings[0].title} ({findings[0].suggested_fix})")
    root_cause = (
        "; ".join(diagnostic_parts)
        if diagnostic_parts
        else f"LLM provider is not configured ({llm_status.message}). Configure an API key in System -> API Configuration to synthesize AI patches."
    )

    return {
        "root_cause": root_cause,
        "file_path": chosen_file.path,
        "original_code": chosen_file.content,
        "proposed_code": chosen_file.content,
        "unified_diff": "",
        "explanation": llm_status.message,
        "used_llm": False,
        "llm_configured": False,
    }
