import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { FolderGit2, Upload, Github, RefreshCw, Trash2, ExternalLink } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/store/useAppStore";
import { Badge, Button, Card, EmptyState, Input } from "@/components/ui/primitives";

interface RepoItem {
  id: string;
  name: string;
  fullName: string;
  sourceType: string;
  defaultBranch: string;
  primaryLanguage: string;
  healthScore: number;
  indexStatus: string;
  fileCount: number;
  findingsCount: number;
}

export function RepositoriesPage() {
  const qc = useQueryClient();
  const navigate = useNavigate();
  const setActiveRepoId = useAppStore((s) => s.setActiveRepoId);

  const [ghFullName, setGhFullName] = useState("");
  const [ghBranch, setGhBranch] = useState("main");
  const [zipName, setZipName] = useState("");
  const [zipFile, setZipFile] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);

  const { data: repos = [], isLoading } = useQuery({
    queryKey: ["repositories"],
    queryFn: () => apiFetch<RepoItem[]>("/api/v1/repositories"),
  });

  const { data: ghStatus } = useQuery({
    queryKey: ["github-status"],
    queryFn: () => apiFetch<{ connected: boolean; username: string }>("/api/v1/github/status"),
  });

  const { data: ghRepos = [] } = useQuery({
    queryKey: ["github-repos"],
    queryFn: () => apiFetch<Array<{ id: number; full_name: string; default_branch: string; private: boolean }>>("/api/v1/github/repositories"),
    enabled: Boolean(ghStatus?.connected),
  });

  const importGithub = useMutation({
    mutationFn: (payload: { fullName: string; branch: string; isPrivate: boolean }) =>
      apiFetch("/api/v1/repositories/import/github", { method: "POST", body: JSON.stringify(payload) }),
    onSuccess: () => {
      setError(null);
      setGhFullName("");
      qc.invalidateQueries({ queryKey: ["repositories"] });
      qc.invalidateQueries({ queryKey: ["analytics-overview"] });
    },
    onError: (e: Error) => setError(e.message),
  });

  const importZip = useMutation({
    mutationFn: async () => {
      if (!zipFile || !zipName.trim()) throw new Error("Provide a repository name and ZIP file");
      const form = new FormData();
      form.append("name", zipName.trim());
      form.append("file", zipFile);
      return apiFetch("/api/v1/repositories/import/zip", { method: "POST", body: form });
    },
    onSuccess: () => {
      setError(null);
      setZipName("");
      setZipFile(null);
      qc.invalidateQueries({ queryKey: ["repositories"] });
      qc.invalidateQueries({ queryKey: ["analytics-overview"] });
    },
    onError: (e: Error) => setError(e.message),
  });

  const reindex = useMutation({
    mutationFn: (id: string) => apiFetch(`/api/v1/repositories/${id}/index`, { method: "POST" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["repositories"] }),
  });

  const remove = useMutation({
    mutationFn: (id: string) => apiFetch(`/api/v1/repositories/${id}`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["repositories"] }),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-white">Repositories</h1>
        <p className="text-xs text-slate-400">Import from GitHub (public or private) or upload a ZIP project for AST & security indexing</p>
      </div>

      {error && <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-300">{error}</div>}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card className="p-5 space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-sm font-medium text-white">
              <Github className="h-4 w-4 text-blue-400" />
              Import GitHub Repository
            </div>
            <Badge tone={ghStatus?.connected ? "emerald" : "neutral"}>
              {ghStatus?.connected ? `Connected: @${ghStatus.username}` : "Public repos / Connect in Integrations"}
            </Badge>
          </div>
          {ghRepos.length > 0 && (
            <select
              className="w-full rounded-lg border border-[#2E3548] bg-[#0B0D12] px-3 py-2 text-xs text-slate-200"
              onChange={(e) => {
                const chosen = ghRepos.find((r) => r.full_name === e.target.value);
                if (chosen) {
                  setGhFullName(chosen.full_name);
                  setGhBranch(chosen.default_branch || "main");
                }
              }}
              value={ghFullName}
            >
              <option value="">Select from your GitHub repositories...</option>
              {ghRepos.map((r) => (
                <option key={r.id} value={r.full_name}>
                  {r.full_name} {r.private ? "(Private)" : "(Public)"}
                </option>
              ))}
            </select>
          )}
          <div className="grid grid-cols-3 gap-2">
            <Input
              className="col-span-2"
              placeholder="owner/repository"
              value={ghFullName}
              onChange={(e) => setGhFullName(e.target.value)}
            />
            <Input placeholder="Branch" value={ghBranch} onChange={(e) => setGhBranch(e.target.value)} />
          </div>
          <Button
            onClick={() => importGithub.mutate({ fullName: ghFullName.trim(), branch: ghBranch.trim(), isPrivate: false })}
            disabled={!ghFullName.trim() || importGithub.isPending}
          >
            {importGithub.isPending ? "Indexing Repository..." : "Import & Index"}
          </Button>
        </Card>

        <Card className="p-5 space-y-3">
          <div className="flex items-center gap-2 text-sm font-medium text-white">
            <Upload className="h-4 w-4 text-violet-400" />
            Upload ZIP Repository
          </div>
          <Input placeholder="Project name (e.g. billing-service)" value={zipName} onChange={(e) => setZipName(e.target.value)} />
          <input
            type="file"
            accept=".zip"
            onChange={(e) => setZipFile(e.target.files?.[0] || null)}
            className="block w-full text-xs text-slate-400 file:mr-3 file:rounded-lg file:border file:border-[#2E3548] file:bg-[#181C27] file:px-3 file:py-1.5 file:text-xs file:font-medium file:text-slate-200"
          />
          <Button variant="secondary" onClick={() => importZip.mutate()} disabled={importZip.isPending}>
            {importZip.isPending ? "Extracting & Analyzing..." : "Upload & Index ZIP"}
          </Button>
        </Card>
      </div>

      {isLoading ? (
        <div className="text-sm text-slate-400">Loading repositories...</div>
      ) : repos.length === 0 ? (
        <EmptyState
          icon={<FolderGit2 className="h-6 w-6" />}
          title="No repositories yet"
          description="Import a GitHub repository or upload a ZIP archive above to get started."
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {repos.map((r) => (
            <Card key={r.id} className="p-5">
              <div className="flex items-start justify-between">
                <div>
                  <h3 className="text-base font-semibold text-white">{r.name}</h3>
                  <p className="text-xs text-slate-500">{r.fullName} • {r.defaultBranch}</p>
                </div>
                <Badge tone={r.indexStatus === "COMPLETED" ? "emerald" : r.indexStatus === "FAILED" ? "rose" : "blue"}>
                  {r.indexStatus}
                </Badge>
              </div>
              <div className="mt-4 flex flex-wrap gap-2 text-xs">
                <Badge tone="violet">{r.primaryLanguage}</Badge>
                <Badge>{r.fileCount} files</Badge>
                <Badge tone="amber">{r.findingsCount} findings</Badge>
                <Badge tone="emerald">{r.healthScore}% health</Badge>
              </div>
              <div className="mt-4 flex items-center gap-2 border-t border-[#222736] pt-3">
                <Button
                  size="sm"
                  onClick={() => {
                    setActiveRepoId(r.id);
                    navigate("/explorer");
                  }}
                >
                  <ExternalLink className="h-3.5 w-3.5" /> Explore Code
                </Button>
                <Button size="sm" variant="secondary" onClick={() => reindex.mutate(r.id)}>
                  <RefreshCw className="h-3.5 w-3.5" /> Re-index
                </Button>
                <Button size="sm" variant="ghost" onClick={() => remove.mutate(r.id)}>
                  <Trash2 className="h-3.5 w-3.5 text-rose-400" />
                </Button>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
