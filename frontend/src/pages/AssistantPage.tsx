import React, { useState } from "react";
import { MessageSquareCode, Send, Sparkles, FileCode2 } from "lucide-react";
import { API_BASE_URL } from "@/lib/api";
import { useAppStore } from "@/store/useAppStore";
import { Badge, Button, Card, Input } from "@/components/ui/primitives";
import { FormattedMessage } from "@/components/ai/FormattedMessage";

interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  references?: Array<{ file_path: string; start_line: number; end_line: number; score: number }>;
  toolNotice?: string;
}

const QUICK_PROMPTS = [
  "Explain the complete architecture.",
  "Find all API endpoints.",
  "Find security vulnerabilities.",
  "Find unused classes or dead code.",
  "Generate a README.",
];

export function AssistantPage() {
  const { activeRepoId, accessToken, llmProvider, llmApiKey } = useAppStore();
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);

  const sendMessage = async (text: string) => {
    if (!text.trim() || streaming) return;
    const userMsg: ChatMessage = { role: "user", content: text.trim() };
    setMessages((prev) => [...prev, userMsg, { role: "assistant", content: "" }]);
    setInput("");
    setStreaming(true);

    try {
      const res = await fetch(`${API_BASE_URL}/api/v1/chat/stream`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
        },
        body: JSON.stringify({
          repositoryId: activeRepoId,
          message: text.trim(),
          llmProvider,
          llmApiKey: llmApiKey || undefined,
        }),
      });

      const raw = await res.text();
      let assembled = "";
      let refs: ChatMessage["references"] = [];
      let toolNotice = "";

      for (const line of raw.split("\n")) {
        if (!line.startsWith("data: ")) continue;
        try {
          const evt = JSON.parse(line.slice(6));
          if (evt.type === "tool") toolNotice = evt.message;
          if (evt.type === "references") refs = evt.references;
          if (evt.type === "token") assembled += evt.content;
        } catch {
          // ignore non-json lines
        }
      }

      setMessages((prev) => {
        const copy = [...prev];
        copy[copy.length - 1] = {
          role: "assistant",
          content: assembled || "No response received from AI engine.",
          references: refs,
          toolNotice,
        };
        return copy;
      });
    } catch (err) {
      setMessages((prev) => {
        const copy = [...prev];
        copy[copy.length - 1] = {
          role: "assistant",
          content: `Error: ${err instanceof Error ? err.message : "Failed to stream response"}`,
        };
        return copy;
      });
    } finally {
      setStreaming(false);
    }
  };

  return (
    <div className="flex h-[calc(100vh-8rem)] flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-semibold text-white">AI Developer Assistant</h1>
          <p className="text-xs text-slate-400">Repository-aware engineering assistant with RAG code citations</p>
        </div>
        <Badge tone={activeRepoId ? "blue" : "amber"}>
          {activeRepoId ? "Repository Context Active" : "No Repository Selected"}
        </Badge>
      </div>

      <div className="flex flex-wrap gap-2">
        {QUICK_PROMPTS.map((q) => (
          <button
            key={q}
            onClick={() => sendMessage(q)}
            className="rounded-lg border border-[#222736] bg-[#12151E] px-3 py-1.5 text-xs text-slate-300 hover:border-blue-500/40 hover:text-white"
          >
            {q}
          </button>
        ))}
      </div>

      <Card className="flex flex-1 flex-col overflow-hidden p-4">
        <div className="flex-1 space-y-4 overflow-y-auto pr-2">
          {messages.length === 0 && (
            <div className="flex h-full flex-col items-center justify-center text-center text-slate-500">
              <MessageSquareCode className="mb-2 h-8 w-8 text-blue-400" />
              <p className="text-sm text-slate-300">Ask anything about your indexed codebase</p>
              <p className="text-xs">DevMind retrieves relevant symbols via RAG and grounds answers with file paths and line numbers.</p>
            </div>
          )}
          {messages.map((m, i) => (
            <div key={i} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}>
              <div
                className={`max-w-3xl rounded-xl px-4 py-3 text-sm ${
                  m.role === "user"
                    ? "bg-blue-600 text-white"
                    : "border border-[#222736] bg-[#0B0D12] text-slate-200"
                }`}
              >
                {m.toolNotice && (
                  <div className="mb-2 flex items-center gap-1.5 text-[11px] text-blue-400">
                    <Sparkles className="h-3 w-3" /> {m.toolNotice}
                  </div>
                )}
                {m.content ? <FormattedMessage content={m.content} /> : <span>{streaming ? "Thinking..." : ""}</span>}
                {m.references && m.references.length > 0 && (
                  <div className="mt-3 flex flex-wrap gap-1.5 border-t border-[#222736] pt-2">
                    {m.references.map((r, idx) => (
                      <span key={idx} className="inline-flex items-center gap-1 rounded bg-[#181C27] px-2 py-0.5 font-mono text-[10px] text-slate-300">
                        <FileCode2 className="h-3 w-3 text-blue-400" />
                        {r.file_path}:L{r.start_line}-{r.end_line}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendMessage(input);
          }}
          className="mt-3 flex gap-2 border-t border-[#222736] pt-3"
        >
          <Input
            placeholder="Ask DevMind AI to analyze, explain, or debug..."
            value={input}
            onChange={(e) => setInput(e.target.value)}
          />
          <Button type="submit" disabled={streaming || !input.trim()}>
            <Send className="h-4 w-4" /> Send
          </Button>
        </form>
      </Card>
    </div>
  );
}
