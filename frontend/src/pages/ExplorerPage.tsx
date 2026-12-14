import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import Editor from "@monaco-editor/react";
import { FileCode2, Search, AlertTriangle, Bot } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/store/useAppStore";
import { Badge, Card, EmptyState, Input } from "@/components/ui/primitives";
import { RightAiPanel } from "@/components/ai/RightAiPanel";

interface TreeFile {
  id: string;
  path: string;
  language: string;
  lineCount: number;
}

interface Finding {
  id: string;
  title: string;
  severity: string;
  category: string;
  filePath: string;
  startLine: number;
  description: string;
}

export function ExplorerPage() {
  const activeRepoId = useAppStore((s) => s.activeRepoId);
  const [selectedPath, setSelectedPath] = useState<string | null>(null);
  const [searchTerm, setSearchTerm] = useState("");
  const [rightTab, setRightTab] = useState<"ai" | "findings">("ai");

  const { data: tree = [] } = useQuery({
    queryKey: ["repo-tree", activeRepoId],
    queryFn: () => apiFetch<TreeFile[]>(`/api/v1/repositories/${activeRepoId}/tree`),
    enabled: Boolean(activeRepoId),
  });

  const { data: fileContent } = useQuery({
    queryKey: ["file-content", activeRepoId, selectedPath],
    queryFn: () =>
      apiFetch<{ path: string; language: string; content: string }>(
        `/api/v1/repositories/${activeRepoId}/files/content?path=${encodeURIComponent(selectedPath!)}`
      ),
    enabled: Boolean(activeRepoId && selectedPath),
  });

  const { data: findings = [] } = useQuery({
    queryKey: ["repo-findings", activeRepoId],
    queryFn: () => apiFetch<Finding[]>(`/api/v1/repositories/${activeRepoId}/findings`),
    enabled: Boolean(activeRepoId),
  });

  if (!activeRepoId) {
    return (
      <EmptyState
        icon={<FileCode2 className="h-6 w-6" />}
        title="Select a repository"
        description="Choose an indexed repository from the top bar dropdown to browse files, inspect symbols, and review inline findings."
      />
    );
  }

  const filteredTree = tree.filter((f) => f.path.toLowerCase().includes(searchTerm.toLowerCase()));
  const fileFindings = findings.filter((f) => f.filePath === selectedPath);

  const monacoLang = (lang?: string) => {
    const map: Record<string, string> = {
      Python: "python",
      Java: "java",
      TypeScript: "typescript",
      JavaScript: "javascript",
      Go: "go",
      Rust: "rust",
      JSON: "json",
      YAML: "yaml",
      Markdown: "markdown",
      SQL: "sql",
    };
    return (lang && map[lang]) || "plaintext";
  };

  return (
    <div className="grid h-[calc(100vh-8rem)] grid-cols-12 gap-4">
      {/* File Tree */}
      <Card className="col-span-3 flex flex-col overflow-hidden p-3">
        <div className="relative mb-3">
          <Search className="absolute left-2.5 top-2.5 h-3.5 w-3.5 text-slate-500" />
          <Input
            className="pl-8 text-xs"
            placeholder="Filter files..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
          />
        </div>
        <div className="flex-1 space-y-0.5 overflow-y-auto">
          {filteredTree.map((f) => (
            <button
              key={f.id}
              onClick={() => setSelectedPath(f.path)}
              className={`flex w-full items-center justify-between rounded-md px-2.5 py-1.5 text-left text-xs transition ${
                selectedPath === f.path ? "bg-blue-600/20 text-blue-300" : "text-slate-300 hover:bg-[#181C27]"
              }`}
            >
              <span className="truncate font-mono">{f.path}</span>
              <span className="ml-2 text-[10px] text-slate-500">{f.lineCount}L</span>
            </button>
          ))}
        </div>
      </Card>

      {/* Monaco Editor */}
      <Card className="col-span-6 flex flex-col overflow-hidden">
        <div className="flex items-center justify-between border-b border-[#222736] px-4 py-2.5">
          <span className="font-mono text-xs text-slate-200">{selectedPath || "Select a file from the explorer"}</span>
          {fileContent && <Badge tone="blue">{fileContent.language}</Badge>}
        </div>
        <div className="flex-1">
          {fileContent ? (
            <Editor
              height="100%"
              theme="vs-dark"
              language={monacoLang(fileContent.language)}
              value={fileContent.content}
              options={{ readOnly: true, minimap: { enabled: false }, fontSize: 13 }}
            />
          ) : (
            <div className="flex h-full items-center justify-center text-xs text-slate-500">
              Click any file on the left to inspect source code
            </div>
          )}
        </div>
      </Card>

      {/* Right Panel: AI Agent & Findings */}
      <Card className="col-span-3 flex flex-col overflow-hidden">
        <div className="grid grid-cols-2 border-b border-[#222736] bg-[#0B0D12] p-1">
          <button
            onClick={() => setRightTab("ai")}
            className={`flex items-center justify-center gap-1.5 rounded-md py-1.5 text-xs font-medium ${
              rightTab === "ai" ? "bg-[#181C27] text-blue-300" : "text-slate-400"
            }`}
          >
            <Bot className="h-3.5 w-3.5" /> AI Agent
          </button>
          <button
            onClick={() => setRightTab("findings")}
            className={`flex items-center justify-center gap-1.5 rounded-md py-1.5 text-xs font-medium ${
              rightTab === "findings" ? "bg-[#181C27] text-amber-300" : "text-slate-400"
            }`}
          >
            <AlertTriangle className="h-3.5 w-3.5" /> Problems ({fileFindings.length})
          </button>
        </div>

        {rightTab === "ai" ? (
          <div className="flex-1 overflow-hidden">
            <RightAiPanel activeFilePath={selectedPath} activeFileContent={fileContent?.content} />
          </div>
        ) : (
          <div className="flex-1 space-y-2.5 overflow-y-auto p-3">
            {fileFindings.length === 0 ? (
              <p className="text-xs text-slate-500">No findings recorded for this file.</p>
            ) : (
              fileFindings.map((fn) => (
                <div key={fn.id} className="rounded-lg border border-[#222736] bg-[#0B0D12] p-2.5">
                  <div className="flex items-center justify-between gap-2">
                    <Badge tone={fn.severity === "CRITICAL" || fn.severity === "HIGH" ? "rose" : "amber"}>{fn.severity}</Badge>
                    <span className="font-mono text-[10px] text-slate-500">L{fn.startLine}</span>
                  </div>
                  <div className="mt-1.5 text-xs font-medium text-slate-200">{fn.title}</div>
                  <p className="mt-1 text-[11px] text-slate-400">{fn.description}</p>
                </div>
              ))
            )}
          </div>
        )}
      </Card>
    </div>
  );
}
