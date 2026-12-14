import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { DiffEditor } from "@monaco-editor/react";
import { Wrench, CheckCircle2, XCircle, RotateCcw, Sparkles } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/store/useAppStore";
import { Badge, Button, Card, EmptyState, Input } from "@/components/ui/primitives";

interface GeneratedFix {
  id: string;
  repositoryId: string;
  promptInstruction: string;
  rootCause: string;
  filePath: string;
  originalCode: string;
  proposedCode: string;
  unifiedDiff: string;
  targetBranch: string;
  status: string;
  verificationSummary: string | null;
  createdAt: string;
}

export function FixesPage() {
  const qc = useQueryClient();
  const { activeRepoId, llmProvider, llmApiKey } = useAppStore();
  const [instruction, setInstruction] = useState("Find and fix the login authentication bug.");
  const [selectedFixId, setSelectedFixId] = useState<string | null>(null);

  const { data: fixes = [] } = useQuery({
    queryKey: ["fixes", activeRepoId],
    queryFn: () => apiFetch<GeneratedFix[]>(activeRepoId ? `/api/v1/fixes?repositoryId=${activeRepoId}` : "/api/v1/fixes"),
  });

  const analyzeFix = useMutation({
    mutationFn: (prompt: string) => {
      if (!activeRepoId) throw new Error("Select a repository from the top bar first");
      return apiFetch<GeneratedFix>("/api/v1/debug/analyze", {
        method: "POST",
        body: JSON.stringify({
          repositoryId: activeRepoId,
          instruction: prompt,
          llmProvider,
          llmApiKey: llmApiKey || undefined,
        }),
      });
    },
    onSuccess: (created) => {
      setSelectedFixId(created.id);
      qc.invalidateQueries({ queryKey: ["fixes"] });
    },
  });

  const actionFix = useMutation({
    mutationFn: ({ id, action }: { id: string; action: "approve" | "reject" | "rollback" }) =>
      apiFetch(`/api/v1/fixes/${id}/${action}`, { method: "POST" }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["fixes"] });
      qc.invalidateQueries({ queryKey: ["test-executions"] });
    },
  });

  const selectedFix = fixes.find((f) => f.id === selectedFixId) || fixes[0] || null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-white">Autonomous Debugging & AI Code Fix</h1>
        <p className="text-xs text-slate-400">
          Diagnose root cause, review before/after diff, approve to isolated branch, and verify in Docker sandbox
        </p>
      </div>

      <Card className="p-4">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            analyzeFix.mutate(instruction);
          }}
          className="flex flex-wrap gap-3"
        >
          <Input
            className="flex-1"
            value={instruction}
            onChange={(e) => setInstruction(e.target.value)}
            placeholder="Describe the bug to diagnose and fix..."
          />
          <Button type="submit" disabled={!activeRepoId || analyzeFix.isPending}>
            <Sparkles className="h-4 w-4" />
            {analyzeFix.isPending ? "Diagnosing & Synthesizing Fix..." : "Run Autonomous Debug"}
          </Button>
        </form>
        {analyzeFix.error && <p className="mt-2 text-xs text-rose-400">{analyzeFix.error.message}</p>}
      </Card>

      {fixes.length === 0 ? (
        <EmptyState
          icon={<Wrench className="h-6 w-6" />}
          title="No proposed fixes yet"
          description="Select an indexed repository and run Autonomous Debug above."
        />
      ) : (
        <div className="grid grid-cols-12 gap-4">
          <Card className="col-span-4 space-y-2 p-3">
            <h2 className="px-1 text-xs font-semibold uppercase tracking-wider text-slate-400">Fix History ({fixes.length})</h2>
            {fixes.map((f) => (
              <button
                key={f.id}
                onClick={() => setSelectedFixId(f.id)}
                className={`w-full rounded-lg border p-3 text-left transition ${
                  selectedFix?.id === f.id ? "border-blue-500/40 bg-blue-600/10" : "border-[#222736] bg-[#0B0D12] hover:bg-[#181C27]"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate font-mono text-xs text-slate-200">{f.filePath}</span>
                  <Badge tone={f.status === "VERIFIED" ? "emerald" : f.status === "REJECTED" ? "rose" : "blue"}>{f.status}</Badge>
                </div>
                <p className="mt-1 line-clamp-2 text-[11px] text-slate-400">{f.promptInstruction}</p>
              </button>
            ))}
          </Card>

          {selectedFix && (
            <Card className="col-span-8 flex flex-col gap-4 p-4">
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[#222736] pb-3">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-sm font-semibold text-white">{selectedFix.filePath}</span>
                    <Badge tone="violet">{selectedFix.targetBranch}</Badge>
                    <Badge tone={selectedFix.status === "VERIFIED" ? "emerald" : "amber"}>{selectedFix.status}</Badge>
                  </div>
                  <p className="mt-1.5 text-xs text-slate-300">
                    <strong className="text-slate-200">Root Cause:</strong> {selectedFix.rootCause}
                  </p>
                  {selectedFix.verificationSummary && (
                    <p className="mt-1 text-xs text-emerald-400">{selectedFix.verificationSummary}</p>
                  )}
                </div>

                <div className="flex flex-wrap gap-2">
                  <Button
                    size="sm"
                    onClick={() => actionFix.mutate({ id: selectedFix.id, action: "approve" })}
                    disabled={actionFix.isPending}
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" /> Accept & Verify
                  </Button>
                  <Button size="sm" variant="secondary" onClick={() => analyzeFix.mutate(selectedFix.promptInstruction)}>
                    <Sparkles className="h-3.5 w-3.5" /> Regenerate
                  </Button>
                  <Button size="sm" variant="danger" onClick={() => actionFix.mutate({ id: selectedFix.id, action: "reject" })}>
                    <XCircle className="h-3.5 w-3.5" /> Reject
                  </Button>
                  <Button size="sm" variant="outline" onClick={() => actionFix.mutate({ id: selectedFix.id, action: "rollback" })}>
                    <RotateCcw className="h-3.5 w-3.5" /> Rollback
                  </Button>
                </div>
              </div>

              <div className="h-96 overflow-hidden rounded-lg border border-[#222736]">
                <DiffEditor
                  height="100%"
                  theme="vs-dark"
                  original={selectedFix.originalCode}
                  modified={selectedFix.proposedCode}
                  options={{ readOnly: true, renderSideBySide: true, fontSize: 12 }}
                />
              </div>
            </Card>
          )}
        </div>
      )}
    </div>
  );
}
