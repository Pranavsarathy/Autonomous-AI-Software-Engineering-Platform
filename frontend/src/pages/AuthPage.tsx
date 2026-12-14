import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Sparkles, ShieldCheck } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAppStore, UserProfile } from "@/store/useAppStore";
import { Button, Card, Input } from "@/components/ui/primitives";

export function AuthPage() {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [username, setUsername] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const setAuth = useAppStore((s) => s.setAuth);
  const navigate = useNavigate();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const path = mode === "login" ? "/api/v1/auth/login" : "/api/v1/auth/register";
      const payload = mode === "login" ? { email, password } : { email, username, fullName, password };
      const res = await apiFetch<{ accessToken: string; refreshToken: string; user: UserProfile }>(path, {
        method: "POST",
        body: JSON.stringify(payload),
      });
      setAuth(res.accessToken, res.refreshToken, res.user);
      navigate("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setLoading(false);
    }
  };

  const handleSkipLogin = async () => {
    setError(null);
    setLoading(true);
    try {
      const res = await apiFetch<{ accessToken: string; refreshToken: string; user: UserProfile }>("/api/v1/auth/guest", {
        method: "POST",
      });
      setAuth(res.accessToken, res.refreshToken, res.user);
      navigate("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Guest sign-in failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#0B0D12] p-4">
      <Card className="w-full max-w-md p-7">
        <div className="mb-6 flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-blue-600 to-violet-600 text-white">
            <Sparkles className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-lg font-semibold text-white">DevMind AI</h1>
            <p className="text-xs text-slate-400">Autonomous Software Engineering Platform</p>
          </div>
        </div>

        <div className="mb-5 grid grid-cols-2 rounded-lg border border-[#222736] bg-[#0B0D12] p-1">
          <button
            type="button"
            onClick={() => setMode("login")}
            className={`rounded-md py-1.5 text-xs font-medium transition ${
              mode === "login" ? "bg-[#181C27] text-white" : "text-slate-400"
            }`}
          >
            Sign In
          </button>
          <button
            type="button"
            onClick={() => setMode("register")}
            className={`rounded-md py-1.5 text-xs font-medium transition ${
              mode === "register" ? "bg-[#181C27] text-white" : "text-slate-400"
            }`}
          >
            Create Account
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-3.5">
          {mode === "register" && (
            <>
              <div>
                <label className="mb-1 block text-xs text-slate-400">Username</label>
                <Input value={username} onChange={(e) => setUsername(e.target.value)} required placeholder="senior-dev" />
              </div>
              <div>
                <label className="mb-1 block text-xs text-slate-400">Full Name</label>
                <Input value={fullName} onChange={(e) => setFullName(e.target.value)} placeholder="Alex Rivera" />
              </div>
            </>
          )}
          <div>
            <label className="mb-1 block text-xs text-slate-400">Email</label>
            <Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required placeholder="engineer@company.com" />
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-400">Password</label>
            <Input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required minLength={8} placeholder="Minimum 8 characters" />
          </div>

          {error && <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-2.5 text-xs text-rose-300">{error}</div>}

          <Button type="submit" disabled={loading} className="w-full">
            {loading ? "Authenticating..." : mode === "login" ? "Sign In" : "Create Account"}
          </Button>
        </form>

        <div className="mt-3">
          <Button type="button" variant="outline" disabled={loading} onClick={handleSkipLogin} className="w-full">
            Skip Login (Continue as Guest)
          </Button>
        </div>

        <div className="mt-5 flex items-center gap-2 border-t border-[#222736] pt-4 text-[11px] text-slate-500">
          <ShieldCheck className="h-4 w-4 text-emerald-400" />
          <span>BCrypt + JWT + Refresh Token Rotation • Sandboxed Execution</span>
        </div>
      </Card>
    </div>
  );
}
