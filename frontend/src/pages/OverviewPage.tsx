import React from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { FolderGit2, ShieldAlert, Bug, TestTube2, Activity, ArrowRight, FileCode2, Sparkles } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { Card, Badge, Button, EmptyState } from "@/components/ui/primitives";
import { EChartBox } from "@/components/charts/EChartBox";

interface OverviewData {
  repositoryCount: number;
  filesAnalyzed: number;
  codeFindings: number;
  criticalSecurityFindings: number;
  highSecurityFindings: number;
  bugsIdentified: number;
  testsGenerated: number;
  testPassRate: number;
  codeQualityScore: number;
  languageDistribution: Record<string, number>;
  recentTasks: Array<{ id: string; taskType: string; status: string; progressPct: number; createdAt: string }>;
  recentRepositories: Array<{ id: string; name: string; primaryLanguage: string; healthScore: number; indexStatus: string }>;
  agentUsage: Array<{ name: string; runs: number }>;
}

export function OverviewPage() {
  const { data, isLoading, error } = useQuery({
    queryKey: ["analytics-overview"],
    queryFn: () => apiFetch<OverviewData>("/api/v1/analytics/overview"),
  });

  if (isLoading) {
    return <div className="p-6 text-sm text-slate-400">Loading platform telemetry...</div>;
  }

  if (error || !data) {
    return (
      <EmptyState
        icon={<Activity className="h-6 w-6" />}
        title="Unable to reach backend telemetry"
        description={error instanceof Error ? error.message : "Verify backend service connection in System -> Settings."}
      />
    );
  }

  const kpis = [
    { label: "Repositories", value: data.repositoryCount, icon: FolderGit2, tone: "text-blue-400" },
    { label: "Files Analyzed", value: data.filesAnalyzed, icon: FileCode2, tone: "text-slate-200" },
    { label: "Code Quality Score", value: `${data.codeQualityScore}/100`, icon: Sparkles, tone: "text-emerald-400" },
    { label: "Critical Security", value: data.criticalSecurityFindings, icon: ShieldAlert, tone: "text-rose-400" },
    { label: "Bugs Identified", value: data.bugsIdentified, icon: Bug, tone: "text-amber-400" },
    { label: "Tests Generated", value: data.testsGenerated, icon: TestTube2, tone: "text-violet-400" },
  ];

  const langEntries = Object.entries(data.languageDistribution || {});

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-white">Engineering Overview</h1>
          <p className="text-xs text-slate-400">Live telemetry from indexed repositories, static analyzers, and autonomous agents</p>
        </div>
        <div className="flex items-center gap-2">
          <Link to="/repositories">
            <Button size="sm">Import Repository</Button>
          </Link>
          <Link to="/assistant">
            <Button variant="secondary" size="sm">Open AI Assistant</Button>
          </Link>
        </div>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-2 gap-4 md:grid-cols-3 lg:grid-cols-6">
        {kpis.map((k) => {
          const Icon = k.icon;
          return (
            <Card key={k.label} className="p-4">
              <div className="flex items-center justify-between">
                <span className="text-xs text-slate-400">{k.label}</span>
                <Icon className={`h-4 w-4 ${k.tone}`} />
              </div>
              <div className="mt-2 text-2xl font-semibold text-white">{k.value}</div>
            </Card>
          );
        })}
      </div>

      {data.repositoryCount === 0 ? (
        <EmptyState
          icon={<FolderGit2 className="h-6 w-6 text-blue-400" />}
          title="No repositories indexed yet"
          description="Connect GitHub or upload a ZIP/local project to activate multi-agent code review, security scanning, and autonomous debugging."
          action={
            <Link to="/repositories">
              <Button>Import Your First Repository</Button>
            </Link>
          }
        />
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
            <Card className="p-5">
              <h2 className="mb-2 text-sm font-medium text-slate-200">Language Distribution</h2>
              <EChartBox
                height={220}
                option={{
                  tooltip: { trigger: "item" },
                  series: [
                    {
                      type: "pie",
                      radius: ["52%", "76%"],
                      itemStyle: { borderRadius: 4, borderColor: "#12151E", borderWidth: 2 },
                      label: { color: "#CBD5E1", fontSize: 11 },
                      data: langEntries.map(([name, value]) => ({ name, value })),
                    },
                  ],
                }}
              />
            </Card>

            <Card className="p-5">
              <h2 className="mb-2 text-sm font-medium text-slate-200">Security Findings by Severity</h2>
              <EChartBox
                height={220}
                option={{
                  tooltip: { trigger: "axis" },
                  grid: { left: 36, right: 16, top: 20, bottom: 28 },
                  xAxis: { type: "category", data: ["Critical", "High", "Code Bugs"], axisLine: { lineStyle: { color: "#2E3548" } } },
                  yAxis: { type: "value", splitLine: { lineStyle: { color: "#1F2433" } } },
                  series: [
                    {
                      type: "bar",
                      barWidth: 32,
                      data: [
                        { value: data.criticalSecurityFindings, itemStyle: { color: "#F43F5E" } },
                        { value: data.highSecurityFindings, itemStyle: { color: "#F59E0B" } },
                        { value: data.bugsIdentified, itemStyle: { color: "#3B82F6" } },
                      ],
                    },
                  ],
                }}
              />
            </Card>

            <Card className="p-5">
              <h2 className="mb-2 text-sm font-medium text-slate-200">Agent Execution Volume</h2>
              <EChartBox
                height={220}
                option={{
                  tooltip: { trigger: "axis" },
                  grid: { left: 36, right: 16, top: 20, bottom: 42 },
                  xAxis: {
                    type: "category",
                    data: data.agentUsage.slice(0, 6).map((a) => a.name.replace(" Agent", "")),
                    axisLabel: { rotate: 20, fontSize: 10 },
                    axisLine: { lineStyle: { color: "#2E3548" } },
                  },
                  yAxis: { type: "value", splitLine: { lineStyle: { color: "#1F2433" } } },
                  series: [
                    {
                      type: "bar",
                      itemStyle: { color: "#7C3AED", borderRadius: [4, 4, 0, 0] },
                      data: data.agentUsage.slice(0, 6).map((a) => a.runs),
                    },
                  ],
                }}
              />
            </Card>
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <Card className="p-5">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-sm font-medium text-slate-200">Recent Repositories</h2>
                <Link to="/repositories" className="flex items-center gap-1 text-xs text-blue-400 hover:underline">
                  View all <ArrowRight className="h-3 w-3" />
                </Link>
              </div>
              <div className="space-y-2.5">
                {data.recentRepositories.map((r) => (
                  <div key={r.id} className="flex items-center justify-between rounded-lg border border-[#222736] bg-[#0B0D12] px-3.5 py-2.5">
                    <div>
                      <div className="text-sm font-medium text-slate-200">{r.name}</div>
                      <div className="text-xs text-slate-500">{r.primaryLanguage}</div>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge tone={r.healthScore >= 80 ? "emerald" : "amber"}>{r.healthScore}% Health</Badge>
                      <Badge tone="blue">{r.indexStatus}</Badge>
                    </div>
                  </div>
                ))}
              </div>
            </Card>

            <Card className="p-5">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-sm font-medium text-slate-200">Recent Agent Tasks</h2>
                <Link to="/tasks" className="flex items-center gap-1 text-xs text-blue-400 hover:underline">
                  Task Center <ArrowRight className="h-3 w-3" />
                </Link>
              </div>
              {data.recentTasks.length === 0 ? (
                <p className="text-xs text-slate-500">No orchestration tasks executed yet.</p>
              ) : (
                <div className="space-y-2.5">
                  {data.recentTasks.map((t) => (
                    <div key={t.id} className="flex items-center justify-between rounded-lg border border-[#222736] bg-[#0B0D12] px-3.5 py-2.5">
                      <div>
                        <div className="text-xs font-medium text-slate-200">{t.taskType}</div>
                        <div className="text-[11px] text-slate-500">{new Date(t.createdAt).toLocaleString()}</div>
                      </div>
                      <Badge tone={t.status === "COMPLETED" ? "emerald" : t.status === "FAILED" ? "rose" : "blue"}>
                        {t.status}
                      </Badge>
                    </div>
                  ))}
                </div>
              )}
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
