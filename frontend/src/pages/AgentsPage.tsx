import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bot, Play, Pause, XCircle, RotateCcw, Terminal } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/store/useAppStore";
import { Badge, Button, Card, EmptyState } from "@/components/ui/primitives";

interface AgentItem {
  id: string;
  agentKey: string;
  name: string;
  description: string;
  status: string;
  totalRuns: number;
  successfulRuns: number;
  avgDurationMs: number;
  lastRunAt: string | null;
}

interface TaskItem {
  id: string;
  taskType: string;
  status: string;
  progressPct: number;
  retryCount: number;
  createdAt: string;
  errorMessage: string | null;
}

export function AgentsPage({ mode = "agents" }: { mode?: "agents" | "orchestration" | "tasks" }) {
  const qc = useQueryClient();
  const activeRepoId = useAppStore((s) => s.activeRepoId);
  const [workflowType, setWorkflowType] = useState("FULL_ANALYSIS");
  const [selectedTaskId, setSelectedTaskId] = useState<string | null>(null);

  const { data: agents = [] } = useQuery({
    queryKey: ["agents"],
    queryFn: () => apiFetch<AgentItem[]>("/api/v1/agents"),
  });

  const { data: tasks = [] } = useQuery({
    queryKey: ["agent-tasks", activeRepoId],
    queryFn: () =>
      apiFetch<TaskItem[]>(
        activeRepoId ? `/api/v1/agents/tasks?repositoryId=${activeRepoId}` : "/api/v1/agents/tasks"
      ),
    refetchInterval: 5000,
  });

  const { data: logs = [] } = useQuery({
    queryKey: ["task-logs", selectedTaskId],
    queryFn: () => apiFetch<Array<{ id: string; level: string; message: string; createdAt: string }>>(`/api/v1/agents/tasks/${selectedTaskId}/logs`),
    enabled: Boolean(selectedTaskId),
  });

  const orchestrate = useMutation({
    mutationFn: () => {
      if (!activeRepoId) throw new Error("Select a repository from the top bar first");
      return apiFetch("/api/v1/agents/orchestrate", {
        method: "POST",
        body: JSON.stringify({ repositoryId: activeRepoId, workflowType }),
      });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["agents"] });
      qc.invalidateQueries({ queryKey: ["agent-tasks"] });
      qc.invalidateQueries({ queryKey: ["analytics-overview"] });
    },
  });

  const taskAction = useMutation({
    mutationFn: ({ id, action }: { id: string; action: "pause" | "cancel" | "retry" }) =>
      apiFetch(`/api/v1/agents/tasks/${id}/${action}`, { method: "POST" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["agent-tasks"] }),
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold text-white">
            {mode === "orchestration" ? "Agent Orchestration" : mode === "tasks" ? "Task Center" : "AI Agents"}
          </h1>
          <p className="text-xs text-slate-400">
            12 specialized autonomous engineering agents coordinated by LangGraph
          </p>
        </div>

        <div className="flex items-center gap-2">
          <select
            value={workflowType}
            onChange={(e) => setWorkflowType(e.target.value)}
            className="rounded-lg border border-[#2E3548] bg-[#12151E] px-3 py-1.5 text-xs text-slate-200"
          >
            <option value="FULL_ANALYSIS">Full Multi-Agent Analysis</option>
            <option value="SECURITY_AUDIT">Security Audit</option>
            <option value="CODE_REVIEW">Code Review & Bugs</option>
            <option value="GENERATE_DOCS">Architecture & Docs</option>
          </select>
          <Button size="sm" onClick={() => orchestrate.mutate()} disabled={!activeRepoId || orchestrate.isPending}>
            <Play className="h-3.5 w-3.5" />
            {orchestrate.isPending ? "Running Orchestrator..." : "Run Orchestration"}
          </Button>
        </div>
      </div>

      {orchestrate.error && (
        <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-300">
          {orchestrate.error.message}
        </div>
      )}

      {mode !== "tasks" && (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
          {agents.map((ag) => (
            <Card key={ag.id} className="p-4">
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <div className="rounded-lg border border-blue-500/20 bg-blue-500/10 p-2 text-blue-400">
                    <Bot className="h-4 w-4" />
                  </div>
                  <div>
                    <h3 className="text-sm font-medium text-white">{ag.name}</h3>
                    <span className="font-mono text-[10px] text-slate-500">{ag.agentKey}</span>
                  </div>
                </div>
                <Badge tone={ag.status === "RUNNING" ? "blue" : "emerald"}>{ag.status}</Badge>
              </div>
              <p className="mt-2.5 text-xs text-slate-400">{ag.description}</p>
              <div className="mt-3 flex items-center justify-between border-t border-[#222736] pt-2.5 text-[11px] text-slate-500">
                <span>Runs: {ag.totalRuns}</span>
                <span>Avg: {ag.avgDurationMs}ms</span>
              </div>
            </Card>
          ))}
        </div>
      )}

      <Card className="p-5">
        <h2 className="mb-3 text-sm font-medium text-white">Orchestration Tasks & Execution Logs</h2>
        {tasks.length === 0 ? (
          <EmptyState
            icon={<Terminal className="h-5 w-5" />}
            title="No agent tasks yet"
            description="Select an indexed repository and click Run Orchestration above."
          />
        ) : (
          <div className="space-y-2.5">
            {tasks.map((t) => (
              <div key={t.id} className="rounded-lg border border-[#222736] bg-[#0B0D12] p-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <span className="text-xs font-semibold text-white">{t.taskType}</span>
                    <span className="ml-2 font-mono text-[10px] text-slate-500">{t.id.slice(0, 8)}</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge tone={t.status === "COMPLETED" ? "emerald" : t.status === "FAILED" ? "rose" : "blue"}>
                      {t.status} ({t.progressPct}%)
                    </Badge>
                    <Button size="sm" variant="ghost" onClick={() => setSelectedTaskId(t.id === selectedTaskId ? null : t.id)}>
                      <Terminal className="h-3.5 w-3.5" /> Logs
                    </Button>
                    <Button size="sm" variant="ghost" onClick={() => taskAction.mutate({ id: t.id, action: "pause" })}>
                      <Pause className="h-3.5 w-3.5" />
                    </Button>
                    <Button size="sm" variant="ghost" onClick={() => taskAction.mutate({ id: t.id, action: "cancel" })}>
                      <XCircle className="h-3.5 w-3.5" />
                    </Button>
                    <Button size="sm" variant="ghost" onClick={() => taskAction.mutate({ id: t.id, action: "retry" })}>
                      <RotateCcw className="h-3.5 w-3.5" />
                    </Button>
                  </div>
                </div>
                {selectedTaskId === t.id && (
                  <div className="mt-3 max-h-48 space-y-1 overflow-y-auto rounded-md border border-[#222736] bg-[#12151E] p-2.5 font-mono text-[11px]">
                    {logs.length === 0 ? (
                      <div className="text-slate-500">No log entries recorded for this task.</div>
                    ) : (
                      logs.map((l) => (
                        <div key={l.id} className="text-slate-300">
                          <span className="text-blue-400">[{l.level}]</span> {l.message}
                        </div>
                      ))
                    )}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
