import React, { useState } from "react";
import { Check, Copy } from "lucide-react";

function CodeBlock({ lang, code }: { lang: string; code: string }) {
  const [copied, setCopied] = useState(false);
  const copy = () => {
    navigator.clipboard.writeText(code);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };
  return (
    <div className="my-2 overflow-hidden rounded-lg border border-[#222736] bg-[#0B0D12]">
      <div className="flex items-center justify-between border-b border-[#222736] px-2.5 py-1 text-[10px] text-slate-400">
        <span className="font-mono">{lang || "code"}</span>
        <button type="button" onClick={copy} className="inline-flex items-center gap-1 hover:text-slate-200">
          {copied ? <Check className="h-3 w-3 text-emerald-400" /> : <Copy className="h-3 w-3" />}
          {copied ? "Copied" : "Copy"}
        </button>
      </div>
      <pre className="overflow-x-auto p-2.5 font-mono text-[11px] leading-relaxed text-slate-200">{code}</pre>
    </div>
  );
}

function renderInline(text: string): React.ReactNode[] {
  const parts = text.split(/(`[^`]+`|\*\*[^*]+\*\*)/g);
  return parts.map((part, i) => {
    if (part.startsWith("`") && part.endsWith("`") && part.length > 2) {
      return (
        <code key={i} className="rounded bg-[#181C27] px-1 py-0.5 font-mono text-[11px] text-blue-300">
          {part.slice(1, -1)}
        </code>
      );
    }
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return (
        <strong key={i} className="font-semibold text-white">
          {part.slice(2, -2)}
        </strong>
      );
    }
    return <React.Fragment key={i}>{part}</React.Fragment>;
  });
}

export function FormattedMessage({ content }: { content: string }) {
  const segments = content.split(/(```[\w-]*\n[\s\S]*?```)/g);
  return (
    <div className="space-y-1.5 leading-relaxed">
      {segments.map((seg, idx) => {
        if (seg.startsWith("```") && seg.endsWith("```")) {
          const firstNl = seg.indexOf("\n");
          const lang = firstNl > 3 ? seg.slice(3, firstNl).trim() : "";
          const code = firstNl > -1 ? seg.slice(firstNl + 1, -3).trimEnd() : seg.slice(3, -3);
          return <CodeBlock key={idx} lang={lang} code={code} />;
        }
        return (
          <div key={idx} className="whitespace-pre-wrap">
            {seg.split("\n").map((line, lidx) => (
              <React.Fragment key={lidx}>
                {lidx > 0 && "\n"}
                {renderInline(line)}
              </React.Fragment>
            ))}
          </div>
        );
      })}
    </div>
  );
}
