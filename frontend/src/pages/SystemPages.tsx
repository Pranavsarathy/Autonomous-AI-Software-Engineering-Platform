import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, Github, KeyRound, History, User, Check } from "lucide-react";
import { apiFetch, API_BASE_URL } from "@/lib/api";
import { useAppStore } from "@/store/useAppStore";
import { Badge, Button, Card, EmptyState, Input } from "@/components/ui/primitives";

export function NotificationsPage() {
  const qc = useQueryClient();
  const { data } = useQuery({
    queryKey: ["notifications"],
    queryFn: () => apiFetch<{ items: Array<{ id: string; type: string; title: string; message: string; isRead: boolean; createdAt: string }> }>("/api/v1/notifications"),
  });

  const markRead = useMutation({
    mutationFn: (id: string) => apiFetch(`/api/v1/notifications/${id}/read`, { method: "POST" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["notifications"] }),
  });

  const items = data?.items || [];
  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold text-white">Notifications</h1>
      {items.length === 0 ? (
        <EmptyState icon={<Bell className="h-6 w-6" />} title="All caught up" description="Real-time alerts from indexing, fixes, and test runs appear here." />
      ) : (
        items.map((n) => (
          <Card key={n.id} className="flex items-center justify-between p-4">
            <div>
              <div className="flex items-center gap-2">
                <Badge tone={n.type === "SUCCESS" ? "emerald" : n.type === "APPROVAL_REQUIRED" ? "amber" : "blue"}>{n.type}</Badge>
                <span className="text-sm font-medium text-white">{n.title}</span>
              </div>
              <p className="mt-1 text-xs text-slate-400">{n.message}</p>
            </div>
            {!n.isRead && (
              <Button size="sm" variant="ghost" onClick={() => markRead.mutate(n.id)}>
                <Check className="h-4 w-4" /> Mark Read
              </Button>
            )}
          </Card>
        ))
      )}
    </div>
  );
}

export function HistoryPage() {
  const { data: logs = [] } = useQuery({
    queryKey: ["audit-logs"],
    queryFn: () => apiFetch<Array<{ id: string; action: string; resourceType: string; resourceId: string; createdAt: string }>>("/api/v1/audit-logs"),
  });

  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold text-white">Execution & Audit History</h1>
      {logs.length === 0 ? (
        <EmptyState icon={<History className="h-6 w-6" />} title="No audit events yet" description="Authentication, repository imports, fix approvals, and PR actions are logged here." />
      ) : (
        <Card className="divide-y divide-[#222736]">
          {logs.map((l) => (
            <div key={l.id} className="flex items-center justify-between px-4 py-3 text-xs">
              <div className="flex items-center gap-3">
                <Badge tone="blue">{l.action}</Badge>
                <span className="text-slate-300">{l.resourceType}</span>
                <span className="font-mono text-slate-500">{l.resourceId}</span>
              </div>
              <span className="text-slate-500">{new Date(l.createdAt).toLocaleString()}</span>
            </div>
          ))}
        </Card>
      )}
    </div>
  );
}

export function IntegrationsPage() {
  const qc = useQueryClient();
  const [pat, setPat] = useState("");
  const [msg, setMsg] = useState<string | null>(null);

  const { data: ghStatus } = useQuery({
    queryKey: ["github-status"],
    queryFn: () => apiFetch<{ oauthConfigured: boolean; connected: boolean; username: string }>("/api/v1/github/status"),
  });

  const connectPat = useMutation({
    mutationFn: () => apiFetch<{ username: string }>("/api/v1/github/token", { method: "POST", body: JSON.stringify({ token: pat }) }),
    onSuccess: (res) => {
      setPat("");
      setMsg(`Connected GitHub account @${res.username}`);
      qc.invalidateQueries({ queryKey: ["github-status"] });
    },
    onError: (e: Error) => setMsg(e.message),
  });

  const startOAuth = async () => {
    const res = await apiFetch<{ configured: boolean; url?: string; message?: string }>("/api/v1/github/oauth/url");
    if (res.configured && res.url) {
      window.location.href = res.url;
    } else {
      setMsg(res.message || "GitHub OAuth App is not configured.");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-white">Integrations & Setup</h1>
        <p className="text-xs text-slate-400">Connect GitHub OAuth or Personal Access Token for private repositories and draft PRs</p>
      </div>

      <Card className="max-w-2xl space-y-4 p-5">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <Github className="h-5 w-5 text-white" />
            <div>
              <h2 className="text-sm font-semibold text-white">GitHub Integration</h2>
              <p className="text-xs text-slate-400">Encrypted at rest with AES-256-GCM</p>
            </div>
          </div>
          <Badge tone={ghStatus?.connected ? "emerald" : "amber"}>
            {ghStatus?.connected ? `Connected (@${ghStatus.username})` : "Not Connected"}
          </Badge>
        </div>

        <Button variant="secondary" onClick={startOAuth}>
          <Github className="h-4 w-4" /> Connect with GitHub OAuth
        </Button>

        <div className="border-t border-[#222736] pt-4">
          <label className="mb-1.5 block text-xs text-slate-400">Or connect using a GitHub Personal Access Token (repo scope)</label>
          <div className="flex gap-2">
            <Input type="password" placeholder="ghp_..." value={pat} onChange={(e) => setPat(e.target.value)} />
            <Button onClick={() => connectPat.mutate()} disabled={!pat.trim() || connectPat.isPending}>
              Connect Token
            </Button>
          </div>
        </div>
        {msg && <p className="text-xs text-blue-400">{msg}</p>}
      </Card>
    </div>
  );
}

export function ApiConfigPage() {
  const { llmProvider, llmApiKey, setLlmConfig } = useAppStore();
  const [provider, setProvider] = useState(llmProvider);
  const [key, setKey] = useState(llmApiKey);
  const [saved, setSaved] = useState(false);

  const { data: status } = useQuery({
    queryKey: ["system-status"],
    queryFn: () => apiFetch<{ backend: string; vercelReady: boolean; aiEngine: { status: string; llm_configured: boolean; llm_message: string } }>("/api/v1/system/status"),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-white">API & Deployment Configuration</h1>
        <p className="text-xs text-slate-400">Configure LLM provider credentials and inspect Vercel / Backend / AI Engine connectivity</p>
      </div>

      <Card className="max-w-2xl space-y-4 p-5">
        <div className="flex items-center gap-2 text-sm font-semibold text-white">
          <KeyRound className="h-4 w-4 text-blue-400" /> LLM Provider Setup
        </div>
        <p className="text-xs text-slate-400">
          Server status: <span className="text-slate-200">{status?.aiEngine?.llm_message || "Checking..."}</span>
        </p>
        <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
          <select
            value={provider}
            onChange={(e) => setProvider(e.target.value as "groq" | "gemini" | "openai" | "anthropic")}
            className="rounded-lg border border-[#2E3548] bg-[#0B0D12] px-3 py-2 text-xs text-slate-200"
          >
            <option value="groq">Groq (Llama 3.3 70B)</option>
            <option value="gemini">Google Gemini (2.5 Flash)</option>
            <option value="openai">OpenAI</option>
            <option value="anthropic">Anthropic Claude</option>
          </select>
          <Input
            className="md:col-span-2"
            type="password"
            placeholder="Session API key (never persisted to localStorage)"
            value={key}
            onChange={(e) => setKey(e.target.value)}
          />
        </div>
        <Button
          onClick={() => {
            setLlmConfig(provider, key);
            setSaved(true);
            setTimeout(() => setSaved(false), 2500);
          }}
        >
          {saved ? "Saved for Session" : "Apply LLM Configuration"}
        </Button>
      </Card>

      <Card className="max-w-2xl space-y-2 p-5 text-xs">
        <h3 className="text-sm font-semibold text-white">Environment & Hosting Endpoints</h3>
        <div className="flex justify-between text-slate-400">
          <span>Active Backend API URL:</span>
          <span className="font-mono text-slate-200">{API_BASE_URL}</span>
        </div>
        <div className="flex justify-between text-slate-400">
          <span>Backend Health:</span>
          <Badge tone="emerald">{status?.backend || "UP"}</Badge>
        </div>
        <div className="flex justify-between text-slate-400">
          <span>AI Engine Health:</span>
          <Badge tone={status?.aiEngine?.status === "UP" ? "emerald" : "amber"}>{status?.aiEngine?.status || "UNKNOWN"}</Badge>
        </div>
      </Card>
    </div>
  );
}

export function ProfilePage() {
  const user = useAppStore((s) => s.user);
  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold text-white">User Profile</h1>
      <Card className="max-w-lg space-y-3 p-5">
        <div className="flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-full bg-blue-600/20 text-blue-400">
            <User className="h-5 w-5" />
          </div>
          <div>
            <div className="text-sm font-semibold text-white">{user?.fullName || user?.username}</div>
            <div className="text-xs text-slate-400">{user?.email}</div>
          </div>
        </div>
        <div className="flex items-center gap-2 pt-2 text-xs">
          <Badge tone="blue">Role: {user?.role || "USER"}</Badge>
          <Badge tone="emerald">Session Active</Badge>
        </div>
      </Card>
    </div>
  );
}
