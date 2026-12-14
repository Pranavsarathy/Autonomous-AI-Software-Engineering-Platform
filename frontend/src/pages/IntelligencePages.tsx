import React from "react";
import { useQuery } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { ShieldAlert, Bug, Code2, Gauge, Layers, Wrench } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/store/useAppStore";
import { Badge, Button, Card, EmptyState } from "@/components/ui/primitives";

interface CodeFinding {
  id: string;
  category: string;
  sourceType: string;
  severity: string;
  title: string;
  description: string;
  filePath: string;
  startLine: number;
  endLine: number;
  evidenceSnippet: string;
  suggestedFix: string;
}

interface SecurityFinding {
  id: string;
  ruleId: string;
  cweId: string;
  vulnerabilityType: string;
  severity: string;
  filePath: string;
  lineNumber: number;
  evidence: string;
  riskExplanation: string;
  remediation: string;
  verificationStatus: string;
}

export function CodeIntelligencePage({
  mode,
}: {
  mode: "review" | "bugs" | "security" | "performance" | "architecture";
}) {
  const activeRepoId = useAppStore((s) => s.activeRepoId);
  const navigate = useNavigate();

  const { data: findings = [] } = useQuery({
    queryKey: ["repo-findings", activeRepoId],
    queryFn: () => apiFetch<CodeFinding[]>(`/api/v1/repositories/${activeRepoId}/findings`),
    enabled: Boolean(activeRepoId) && mode !== "security" && mode !== "architecture",
  });

  const { data: securityData } = useQuery({
    queryKey: ["repo-security", activeRepoId],
    queryFn: () => apiFetch<{ findings: SecurityFinding[]; disclaimer: string }>(`/api/v1/repositories/${activeRepoId}/security`),
    enabled: Boolean(activeRepoId) && mode === "security",
  });

  const { data: archData } = useQuery({
    queryKey: ["repo-arch", activeRepoId],
    queryFn: () =>
      apiFetch<{
        dependency_graph: Record<string, string[]>;
        call_graph: Record<string, string[]>;
        language_coverage: Array<{ language: string; file_count: number; ast_supported: boolean; complexity_supported: boolean; security_supported: boolean }>;
      }>(`/api/v1/repositories/${activeRepoId}/architecture`),
    enabled: Boolean(activeRepoId) && mode === "architecture",
  });

  if (!activeRepoId) {
    return (
      <EmptyState
        icon={<Code2 className="h-6 w-6" />}
        title="No Repository Selected"
        description="Select a repository from the top bar to inspect static and AI code intelligence."
      />
    );
  }

  if (mode === "security") {
    const secList = securityData?.findings || [];
    return (
      <div className="space-y-5">
        <div>
          <h1 className="text-xl font-semibold text-white">Security Scanner</h1>
          <p className="text-xs text-slate-400">{securityData?.disclaimer}</p>
        </div>
        {secList.length === 0 ? (
          <EmptyState icon={<ShieldAlert className="h-6 w-6 text-emerald-400" />} title="No static security issues detected" description="Automated rules found no CWE patterns in indexed files." />
        ) : (
          <div className="space-y-3">
            {secList.map((s) => (
              <Card key={s.id} className="p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Badge tone={s.severity === "CRITICAL" || s.severity === "HIGH" ? "rose" : "amber"}>{s.severity}</Badge>
                    <Badge tone="violet">{s.cweId}</Badge>
                    <span className="text-sm font-semibold text-white">{s.vulnerabilityType}</span>
                  </div>
                  <span className="font-mono text-xs text-slate-400">{s.filePath}:L{s.lineNumber}</span>
                </div>
                <p className="mt-2 text-xs text-slate-300">{s.riskExplanation}</p>
                <pre className="mt-2 overflow-x-auto rounded-md border border-[#222736] bg-[#0B0D12] p-2 font-mono text-[11px] text-rose-300">
                  {s.evidence}
                </pre>
                <div className="mt-2 text-xs text-emerald-400">Remediation: {s.remediation}</div>
              </Card>
            ))}
          </div>
        )}
      </div>
    );
  }

  if (mode === "architecture") {
    const deps = Object.entries(archData?.dependency_graph || {});
    const coverage = archData?.language_coverage || [];
    return (
      <div className="space-y-5">
        <div>
          <h1 className="text-xl font-semibold text-white">Architecture & Language Coverage</h1>
          <p className="text-xs text-slate-400">Module dependency graph, call graph, and per-language analysis coverage</p>
        </div>
        <Card className="p-4">
          <h2 className="mb-3 text-sm font-medium text-white">Supported Analysis Coverage</h2>
          <div className="grid grid-cols-1 gap-2 md:grid-cols-3">
            {coverage.map((c) => (
              <div key={c.language} className="rounded-lg border border-[#222736] bg-[#0B0D12] p-3 text-xs">
                <div className="flex items-center justify-between font-medium text-white">
                  <span>{c.language}</span>
                  <span>{c.file_count} files</span>
                </div>
                <div className="mt-2 flex gap-1.5">
                  <Badge tone={c.ast_supported ? "emerald" : "neutral"}>AST</Badge>
                  <Badge tone={c.complexity_supported ? "emerald" : "neutral"}>Complexity</Badge>
                  <Badge tone={c.security_supported ? "emerald" : "neutral"}>Security</Badge>
                </div>
              </div>
            ))}
          </div>
        </Card>
        <Card className="p-4">
          <h2 className="mb-3 text-sm font-medium text-white">Module Dependency Graph</h2>
          <div className="space-y-2 font-mono text-xs">
            {deps.map(([file, imports]) => (
              <div key={file} className="rounded-lg border border-[#222736] bg-[#0B0D12] p-2.5">
                <span className="text-blue-400">{file}</span>
                <span className="mx-2 text-slate-500">→</span>
                <span className="text-slate-300">{imports.length ? imports.join(", ") : "(no external imports)"}</span>
              </div>
            ))}
          </div>
        </Card>
      </div>
    );
  }

  const filtered = findings.filter((f) => {
    if (mode === "bugs") return f.category === "BUG" || f.category === "DEAD_CODE";
    if (mode === "performance") return f.category === "PERFORMANCE";
    return true;
  });

  const titles = {
    review: { title: "Code Review", icon: <Code2 className="h-5 w-5 text-blue-400" /> },
    bugs: { title: "Bug Detection", icon: <Bug className="h-5 w-5 text-amber-400" /> },
    performance: { title: "Performance Analysis", icon: <Gauge className="h-5 w-5 text-violet-400" /> },
  };

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          {titles[mode].icon}
          <div>
            <h1 className="text-xl font-semibold text-white">{titles[mode].title}</h1>
            <p className="text-xs text-slate-400">Distinguishes deterministic AST findings from AI-generated suggestions</p>
          </div>
        </div>
        <Button size="sm" onClick={() => navigate("/fixes")}>
          <Wrench className="h-3.5 w-3.5" /> Autonomous Fix Engine
        </Button>
      </div>

      {filtered.length === 0 ? (
        <EmptyState icon={<Layers className="h-6 w-6" />} title="No findings in this category" description="Re-index the repository or run full orchestration." />
      ) : (
        <div className="space-y-3">
          {filtered.map((f) => (
            <Card key={f.id} className="p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Badge tone={f.severity === "HIGH" || f.severity === "CRITICAL" ? "rose" : "amber"}>{f.severity}</Badge>
                  <Badge tone={f.sourceType === "DETERMINISTIC" ? "blue" : "violet"}>{f.sourceType}</Badge>
                  <span className="text-sm font-medium text-white">{f.title}</span>
                </div>
                <span className="font-mono text-xs text-slate-400">{f.filePath}:L{f.startLine}-{f.endLine}</span>
              </div>
              <p className="mt-2 text-xs text-slate-300">{f.description}</p>
              {f.evidenceSnippet && (
                <pre className="mt-2 overflow-x-auto rounded border border-[#222736] bg-[#0B0D12] p-2 font-mono text-[11px] text-slate-300">
                  {f.evidenceSnippet}
                </pre>
              )}
              {f.suggestedFix && <div className="mt-2 text-xs text-blue-400">Suggestion: {f.suggestedFix}</div>}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
