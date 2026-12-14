import React, { useState } from "react";
import { Bot, Send, ShieldAlert, Sparkles, FileCode2, Bug, Trash2 } from "lucide-react";
import { API_BASE_URL } from "@/lib/api";
import { useAppStore } from "@/store/useAppStore";
import { Badge, Button, Input } from "@/components/ui/primitives";
import { FormattedMessage } from "@/components/ai/FormattedMessage";

interface DetectedProblem {
  severity: string;
  category?: string;
  vulnerability_type?: string;
  cwe_id?: string;
  title?: string;
  description?: string;
  risk_explanation?: string;
  file_path: string;
  start_line?: number;
  line_number?: number;
}

interface ChatMsg {
  role: "user" | "assistant";
  content: string;
  provider?: string;
  model?: string;
  references?: Array<{ file_path: string; start_line: number; end_line: number }>;
  problems?: DetectedProblem[];
}

export function RightAiPanel({
  activeFilePath,
  activeFileContent,
}: {
  activeFilePath?: string | null;
  activeFileContent?: string | null;
}) {
  const { activeRepoId, accessToken, llmProvider, llmApiKey, setLlmConfig } = useAppStore();
  const [messages, setMessages] = useState<ChatMsg[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);

  const sendPrompt = async (text: string) => {
    if (!text.trim() || loading) return;
    const nextHistory = [...messages, { role: "user" as const, content: text.trim() }];
    setMessages([...nextHistory, { role: "assistant", content: "" }]);
    setInput("");
    setLoading(true);

    try {
      const res = await fetch(`${API_BASE_URL}/api/v1/chat/stream`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
        },
        body: JSON.stringify({
          repositoryId: activeRepoId,
          activeFilePath: activeFilePath || undefined,
          activeFileContent: activeFileContent || undefined,
          message: text.trim(),
          history: nextHistory.slice(-6).map((m) => ({ role: m.role, content: m.content })),
          llmProvider,
          llmApiKey: llmApiKey || undefined,
        }),
      });

      const raw = await res.text();
      let content = "";
      let refs: ChatMsg["references"] = [];
      let problems: DetectedProblem[] = [];
      let provider = llmProvider;
      let model = "";

      for (const line of raw.split("\n")) {
        if (!line.startsWith("data: ")) continue;
        try {
          const evt = JSON.parse(line.slice(6));
          if (evt.type === "references") refs = evt.references;
          if (evt.type === "problems") {
            problems = [...(evt.findings || []), ...(evt.security || [])];
          }
          if (evt.type === "token") content += evt.content;
          if (evt.type === "done") {
            if (evt.provider) provider = evt.provider;
            if (evt.model) model = evt.model;
          }
        } catch {
          // ignore malformed SSE chunk
        }
      }

      setMessages((prev) => {
        const copy = [...prev];
        copy[copy.length - 1] = {
          role: "assistant",
          content: content || "No response received.",
          provider,
          model,
          references: refs,
          problems,
        };
        return copy;
      });
    } catch (err) {
      setMessages((prev) => {
        const copy = [...prev];
        copy[copy.length - 1] = {
          role: "assistant",
          content: `Error: ${err instanceof Error ? err.message : "Failed to contact AI agent"}`,
        };
        return copy;
      });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex h-full flex-col bg-[#0F1219]">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-[#222736] px-3.5 py-2.5">
        <div className="flex items-center gap-2">
          <div className="flex h-6 w-6 items-center justify-center rounded-md bg-gradient-to-br from-blue-600 to-violet-600 text-white">
            <Bot className="h-3.5 w-3.5" />
          </div>
          <span className="text-xs font-semibold text-white">DevMind AI Agent</span>
        </div>
        <div className="flex items-center gap-1.5">
          <select
            value={llmProvider}
            onChange={(e) => setLlmConfig(e.target.value as "groq" | "gemini" | "openai" | "anthropic", llmApiKey)}
            className="rounded border border-[#2E3548] bg-[#0B0D12] px-2 py-1 text-[11px] text-slate-200 focus:outline-none"
          >
            <option value="groq">Groq</option>
            <option value="gemini">Gemini</option>
            <option value="openai">OpenAI</option>
            <option value="anthropic">Claude</option>
          </select>
          {messages.length > 0 && (
            <button
              onClick={() => setMessages([])}
              className="rounded p-1 text-slate-400 hover:bg-[#181C27] hover:text-slate-200"
              title="Clear chat"
            >
              <Trash2 className="h-3.5 w-3.5" />
            </button>
          )}
        </div>
      </div>

      {/* Quick Actions */}
      <div className="flex flex-wrap gap-1.5 border-b border-[#222736] bg-[#0B0D12]/60 px-3 py-2">
        <button
          onClick={() =>
            sendPrompt(
              activeFilePath
                ? `Detect all syntax errors, bugs, security vulnerabilities, and problems in ${activeFilePath} and show the exact fixes.`
                : "Detect all errors, bugs, and security problems in the active repository and explain how to fix them."
            )
          }
          className="inline-flex items-center gap-1 rounded-md border border-rose-500/30 bg-rose-500/10 px-2 py-1 text-[11px] font-medium text-rose-300 hover:bg-rose-500/20"
        >
          <Bug className="h-3 w-3" /> Detect All Errors & Problems
        </button>
        <button
          onClick={() => sendPrompt("Explain this code and suggest improvements.")}
          className="inline-flex items-center gap-1 rounded-md border border-blue-500/30 bg-blue-500/10 px-2 py-1 text-[11px] font-medium text-blue-300 hover:bg-blue-500/20"
        >
          <Sparkles className="h-3 w-3" /> Explain & Refactor
        </button>
      </div>

      {/* Chat Messages */}
      <div className="flex-1 space-y-3 overflow-y-auto p-3">
        {messages.length === 0 ? (
          <div className="flex h-full flex-col items-center justify-center px-4 text-center">
            <Bot className="mb-2 h-8 w-8 text-blue-400" />
            <p className="text-xs font-medium text-slate-200">ChatGPT-Style Code Agent</p>
            <p className="mt-1 text-[11px] text-slate-400">
              Powered by Groq & Gemini. Ask any question or click <strong className="text-slate-300">Detect All Errors & Problems</strong> to scan your code.
            </p>
          </div>
        ) : (
          messages.map((m, idx) => (
            <div key={idx} className={`flex flex-col ${m.role === "user" ? "items-end" : "items-start"}`}>
              <div
                className={`max-w-[92%] rounded-xl px-3 py-2.5 text-xs leading-relaxed ${
                  m.role === "user"
                    ? "bg-blue-600 text-white"
                    : "border border-[#222736] bg-[#12151E] text-slate-200"
                }`}
              >
                {m.role === "assistant" && m.provider && (
                  <div className="mb-1.5 flex items-center gap-1.5 text-[10px] text-slate-400">
                    <Badge tone="violet">{m.provider.toUpperCase()}</Badge>
                    {m.model && <span className="font-mono">{m.model}</span>}
                  </div>
                )}

                {m.problems && m.problems.length > 0 && (
                  <div className="mb-2.5 space-y-1.5 rounded-lg border border-rose-500/20 bg-rose-500/5 p-2">
                    <div className="flex items-center gap-1 text-[10px] font-semibold text-rose-300">
                      <ShieldAlert className="h-3 w-3" /> Detected {m.problems.length} Problem(s)
                    </div>
                    {m.problems.slice(0, 6).map((p, pidx) => (
                      <div key={pidx} className="text-[11px] text-slate-300">
                        <span className="font-mono text-amber-300">
                          [{p.severity}] {p.file_path}:L{p.start_line || p.line_number || 1}
                        </span>{" "}
                        — {p.title || p.vulnerability_type}
                      </div>
                    ))}
                  </div>
                )}

                {m.content ? <FormattedMessage content={m.content} /> : <span>{loading ? "Thinking & scanning..." : ""}</span>}

                {m.references && m.references.length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-1 border-t border-[#222736] pt-1.5">
                    {m.references.map((r, ridx) => (
                      <span
                        key={ridx}
                        className="inline-flex items-center gap-1 rounded bg-[#181C27] px-1.5 py-0.5 font-mono text-[10px] text-slate-300"
                      >
                        <FileCode2 className="h-2.5 w-2.5 text-blue-400" />
                        {r.file_path}:L{r.start_line}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </div>
          ))
        )}
      </div>

      {/* Input */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          sendPrompt(input);
        }}
        className="flex gap-2 border-t border-[#222736] p-3"
      >
        <Input
          className="text-xs"
          placeholder={activeFilePath ? `Ask about ${activeFilePath}...` : "Ask anything about your code..."}
          value={input}
          onChange={(e) => setInput(e.target.value)}
        />
        <Button type="submit" size="sm" disabled={loading || !input.trim()}>
          <Send className="h-3.5 w-3.5" />
        </Button>
      </form>
    </div>
  );
}
