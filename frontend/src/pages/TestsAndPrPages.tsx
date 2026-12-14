import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { TestTube2, Play, GitPullRequest, FileText, CheckCircle2 } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/store/useAppStore";
import { Badge, Button, Card, EmptyState, Input } from "@/components/ui/primitives";

export function TestsPage({ mode }: { mode: "generate" | "execute" }) {
  const qc = useQueryClient();
  const activeRepoId = useAppStore((s) => s.activeRepoId);
  const [framework, setFramework] = useState("PYTEST");
  const [testType, setTestType] = useState("UNIT");
  const [targetFilePath, setTargetFilePath] = useState("");

  const { data: tree = [] } = useQuery({
    queryKey: ["repo-tree", activeRepoId],
    queryFn: () => apiFetch<Array<{ path: string }>>(`/api/v1/repositories/${activeRepoId}/tree`),
    enabled: Boolean(activeRepoId),
  });

  const { data: suites = [] } = useQuery({
    queryKey: ["test-suites", activeRepoId],
    queryFn: () =>
      apiFetch<Array<{ id: string; framework: string; testType: string; filePath: string; testCode: string }>>(
        `/api/v1/tests/suites?repositoryId=${activeRepoId}`
      ),
    enabled: Boolean(activeRepoId),
  });

  const { data: executions = [] } = useQuery({
    queryKey: ["test-executions", activeRepoId],
    queryFn: () =>
      apiFetch<
        Array<{
          id: string;
          status: string;
          totalTests: number;
          passedTests: number;
          failedTests: number;
          coveragePct: number;
          durationMs: number;
          errorDetails: string | null;
          stdoutLog: string;
          sandboxContainerId: string | null;
        }>
      >(activeRepoId ? `/api/v1/tests/executions?repositoryId=${activeRepoId}` : "/api/v1/tests/executions"),
  });

  const generate = useMutation({
    mutationFn: () => {
      if (!activeRepoId || !targetFilePath) throw new Error("Select repository and target file");
      return apiFetch("/api/v1/tests/generate", {
        method: "POST",
        body: JSON.stringify({ repositoryId: activeRepoId, framework, testType, targetFilePath }),
      });
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ["test-suites"] }),
  });

  const execute = useMutation({
    mutationFn: (suiteId: string) => apiFetch(`/api/v1/tests/execute/${suiteId}`, { method: "POST" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["test-executions"] }),
  });

  if (!activeRepoId) {
    return <EmptyState icon={<TestTube2 className="h-6 w-6" />} title="Select a Repository" description="Choose a repository from the top bar to generate or execute tests." />;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-white">{mode === "generate" ? "Automated Test Generation" : "Sandboxed Test Execution"}</h1>
        <p className="text-xs text-slate-400">Supports JUnit 5, Pytest, Jest, Vitest, and Playwright inside isolated Docker containers</p>
      </div>

      {mode === "generate" && (
        <Card className="grid grid-cols-1 gap-3 p-4 md:grid-cols-4">
          <select value={targetFilePath} onChange={(e) => setTargetFilePath(e.target.value)} className="rounded-lg border border-[#2E3548] bg-[#0B0D12] px-3 py-2 text-xs text-slate-200">
            <option value="">Select target source file...</option>
            {tree.map((f) => (
              <option key={f.path} value={f.path}>{f.path}</option>
            ))}
          </select>
          <select value={framework} onChange={(e) => setFramework(e.target.value)} className="rounded-lg border border-[#2E3548] bg-[#0B0D12] px-3 py-2 text-xs text-slate-200">
            <option value="PYTEST">Pytest</option>
            <option value="JUNIT5">JUnit 5 + Mockito</option>
            <option value="VITEST">Vitest</option>
            <option value="JEST">Jest</option>
            <option value="PLAYWRIGHT">Playwright</option>
          </select>
          <select value={testType} onChange={(e) => setTestType(e.target.value)} className="rounded-lg border border-[#2E3548] bg-[#0B0D12] px-3 py-2 text-xs text-slate-200">
            <option value="UNIT">Unit Tests</option>
            <option value="INTEGRATION">Integration Tests</option>
            <option value="REGRESSION">Regression Tests</option>
            <option value="E2E">End-to-End Tests</option>
          </select>
          <Button onClick={() => generate.mutate()} disabled={!targetFilePath || generate.isPending}>
            {generate.isPending ? "Generating..." : "Generate Test Suite"}
          </Button>
        </Card>
      )}

      <div className="space-y-3">
        <h2 className="text-sm font-medium text-white">Generated Test Suites ({suites.length})</h2>
        {suites.map((s) => (
          <Card key={s.id} className="p-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Badge tone="violet">{s.framework}</Badge>
                <Badge tone="blue">{s.testType}</Badge>
                <span className="font-mono text-xs text-slate-200">{s.filePath}</span>
              </div>
              <Button size="sm" onClick={() => execute.mutate(s.id)} disabled={execute.isPending}>
                <Play className="h-3.5 w-3.5" /> Run in Sandbox
              </Button>
            </div>
            <pre className="mt-3 max-h-48 overflow-auto rounded-lg border border-[#222736] bg-[#0B0D12] p-3 font-mono text-xs text-slate-300">
              {s.testCode}
            </pre>
          </Card>
        ))}
      </div>

      <div className="space-y-3">
        <h2 className="text-sm font-medium text-white">Sandbox Execution Reports ({executions.length})</h2>
        {executions.map((ex) => (
          <Card key={ex.id} className="p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Badge tone={ex.status === "PASSED" ? "emerald" : ex.status === "FAILED" ? "rose" : "amber"}>{ex.status}</Badge>
                <span className="text-xs text-slate-300">
                  Total: {ex.totalTests} | Passed: {ex.passedTests} | Failed: {ex.failedTests} | Coverage: {ex.coveragePct}% | {ex.durationMs}ms
                </span>
              </div>
              {ex.sandboxContainerId && <span className="font-mono text-[10px] text-slate-500">Container: {ex.sandboxContainerId}</span>}
            </div>
            {ex.errorDetails && <p className="mt-2 text-xs text-amber-300">{ex.errorDetails}</p>}
          </Card>
        ))}
      </div>
    </div>
  );
}

export function PullRequestsPage() {
  const qc = useQueryClient();
  const activeRepoId = useAppStore((s) => s.activeRepoId);
  const [title, setTitle] = useState("");
  const [headBranch, setHeadBranch] = useState("devmind/fix-auth");
  const [baseBranch, setBaseBranch] = useState("main");

  const { data: prs = [] } = useQuery({
    queryKey: ["pull-requests", activeRepoId],
    queryFn: () =>
      apiFetch<Array<{ id: string; title: string; headBranch: string; baseBranch: string; status: string; aiReviewSummary: string; githubUrl: string | null }>>(
        activeRepoId ? `/api/v1/pull-requests?repositoryId=${activeRepoId}` : "/api/v1/pull-requests"
      ),
  });

  const prepare = useMutation({
    mutationFn: () => {
      if (!activeRepoId) throw new Error("Select a repository first");
      return apiFetch("/api/v1/pull-requests/prepare", {
        method: "POST",
        body: JSON.stringify({ repositoryId: activeRepoId, title, headBranch, baseBranch }),
      });
    },
    onSuccess: () => {
      setTitle("");
      qc.invalidateQueries({ queryKey: ["pull-requests"] });
    },
  });

  const publish = useMutation({
    mutationFn: (id: string) => apiFetch(`/api/v1/pull-requests/${id}/publish`, { method: "POST" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["pull-requests"] }),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-white">Pull Requests & GitHub Automation</h1>
        <p className="text-xs text-slate-400">Draft PRs require explicit confirmation before publishing to GitHub. Auto-merge is disabled.</p>
      </div>

      <Card className="grid grid-cols-1 gap-3 p-4 md:grid-cols-4">
        <Input placeholder="PR Title" value={title} onChange={(e) => setTitle(e.target.value)} />
        <Input placeholder="Head Branch" value={headBranch} onChange={(e) => setHeadBranch(e.target.value)} />
        <Input placeholder="Base Branch" value={baseBranch} onChange={(e) => setBaseBranch(e.target.value)} />
        <Button onClick={() => prepare.mutate()} disabled={!activeRepoId || !title.trim() || prepare.isPending}>
          <GitPullRequest className="h-4 w-4" /> Prepare Draft PR
        </Button>
      </Card>

      <div className="space-y-3">
        {prs.map((pr) => (
          <Card key={pr.id} className="p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <div className="flex items-center gap-2">
                  <span className="text-sm font-semibold text-white">{pr.title}</span>
                  <Badge tone={pr.status === "OPEN" ? "emerald" : "blue"}>{pr.status}</Badge>
                </div>
                <p className="font-mono text-xs text-slate-500">{pr.headBranch} → {pr.baseBranch}</p>
              </div>
              {pr.status === "DRAFT" && (
                <Button size="sm" variant="secondary" onClick={() => publish.mutate(pr.id)}>
                  <CheckCircle2 className="h-3.5 w-3.5" /> Confirm & Publish Draft to GitHub
                </Button>
              )}
              {pr.githubUrl && (
                <a href={pr.githubUrl} target="_blank" rel="noreferrer" className="text-xs text-blue-400 hover:underline">
                  View on GitHub →
                </a>
              )}
            </div>
            <p className="mt-2 text-xs text-slate-300">{pr.aiReviewSummary}</p>
          </Card>
        ))}
      </div>
    </div>
  );
}

export function DocumentationPage() {
  const activeRepoId = useAppStore((s) => s.activeRepoId);
  const { data: docs = [] } = useQuery({
    queryKey: ["repo-docs", activeRepoId],
    queryFn: () => apiFetch<Array<{ id: string; title: string; docType: string; contentMarkdown: string }>>(`/api/v1/repositories/${activeRepoId}/documentation`),
    enabled: Boolean(activeRepoId),
  });

  if (!activeRepoId) {
    return <EmptyState icon={<FileText className="h-6 w-6" />} title="Select a Repository" description="Select a repository to view generated architecture and API documentation." />;
  }

  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold text-white">Generated Documentation</h1>
      {docs.length === 0 ? (
        <EmptyState icon={<FileText className="h-6 w-6" />} title="No documentation generated yet" description="Run Full Analysis or Architecture & Docs orchestration in AI Agents." />
      ) : (
        docs.map((d) => (
          <Card key={d.id} className="p-5">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-sm font-semibold text-white">{d.title}</h2>
              <Badge tone="blue">{d.docType}</Badge>
            </div>
            <pre className="whitespace-pre-wrap rounded-lg border border-[#222736] bg-[#0B0D12] p-4 font-mono text-xs text-slate-300">
              {d.contentMarkdown}
            </pre>
          </Card>
        ))
      )}
    </div>
  );
}
