import React, { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  BarChart3,
  Bell,
  Bot,
  Bug,
  ChevronDown,
  Code2,
  Cpu,
  FileCode2,
  FileText,
  FolderGit2,
  Gauge,
  GitPullRequest,
  History,
  KeyRound,
  LayoutDashboard,
  Layers,
  LogOut,
  Menu,
  MessageSquareCode,
  Play,
  Plug,
  Settings,
  ShieldAlert,
  Sparkles,
  TestTube2,
  User,
  Wrench,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/store/useAppStore";
import { cn, Badge } from "@/components/ui/primitives";
import { RightAiPanel } from "@/components/ai/RightAiPanel";

const NAV_SECTIONS = [
  {
    label: "WORKSPACE",
    items: [
      { to: "/", label: "Overview", icon: LayoutDashboard },
      { to: "/repositories", label: "Repositories", icon: FolderGit2 },
      { to: "/explorer", label: "Repository Explorer", icon: FileCode2 },
    ],
  },
  {
    label: "AI ENGINE",
    items: [
      { to: "/assistant", label: "AI Assistant", icon: MessageSquareCode },
      { to: "/agents", label: "AI Agents", icon: Bot },
      { to: "/orchestration", label: "Agent Orchestration", icon: Cpu },
      { to: "/tasks", label: "Task Center", icon: Activity },
    ],
  },
  {
    label: "CODE INTELLIGENCE",
    items: [
      { to: "/code-review", label: "Code Review", icon: Code2 },
      { to: "/bugs", label: "Bug Detection", icon: Bug },
      { to: "/security", label: "Security Scanner", icon: ShieldAlert },
      { to: "/performance", label: "Performance Analysis", icon: Gauge },
      { to: "/architecture", label: "Architecture Analysis", icon: Layers },
    ],
  },
  {
    label: "AUTOMATION",
    items: [
      { to: "/fixes", label: "AI Code Fix", icon: Wrench },
      { to: "/tests/generate", label: "Test Generation", icon: TestTube2 },
      { to: "/tests/execute", label: "Test Execution", icon: Play },
      { to: "/pull-requests", label: "Pull Requests", icon: GitPullRequest },
      { to: "/documentation", label: "Documentation", icon: FileText },
    ],
  },
  {
    label: "MONITORING",
    items: [
      { to: "/analytics", label: "Analytics", icon: BarChart3 },
      { to: "/history", label: "Execution History", icon: History },
      { to: "/notifications", label: "Notifications", icon: Bell },
    ],
  },
  {
    label: "SYSTEM",
    items: [
      { to: "/integrations", label: "Integrations", icon: Plug },
      { to: "/settings", label: "Settings", icon: Settings },
      { to: "/api-config", label: "API Configuration", icon: KeyRound },
      { to: "/profile", label: "User Profile", icon: User },
    ],
  },
];

export function AppShell() {
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [rightAiOpen, setRightAiOpen] = useState(true);
  const { user, clearAuth, activeRepoId, setActiveRepoId } = useAppStore();
  const navigate = useNavigate();

  const { data: repos = [] } = useQuery({
    queryKey: ["repositories"],
    queryFn: () => apiFetch<Array<{ id: string; name: string; primaryLanguage: string }>>("/api/v1/repositories"),
  });

  const { data: systemStatus } = useQuery({
    queryKey: ["system-status"],
    queryFn: () =>
      apiFetch<{ backend: string; aiEngine: { status: string; llm_configured: boolean } }>("/api/v1/system/status"),
    refetchInterval: 30000,
  });

  const { data: notifData } = useQuery({
    queryKey: ["notifications"],
    queryFn: () => apiFetch<{ unreadCount: number }>("/api/v1/notifications"),
    refetchInterval: 15000,
  });

  const handleLogout = async () => {
    try {
      await apiFetch("/api/v1/auth/logout", { method: "POST" });
    } catch {
      // ignore
    }
    clearAuth();
    navigate("/auth");
  };

  return (
    <div className="flex h-screen w-full overflow-hidden bg-[#0B0D12] text-slate-100">
      {/* Persistent Left Sidebar */}
      <aside
        className={cn(
          "flex flex-col border-r border-[#222736] bg-[#0F1219] transition-all duration-200",
          sidebarOpen ? "w-64" : "w-16"
        )}
      >
        <div className="flex h-14 items-center justify-between border-b border-[#222736] px-4">
          {sidebarOpen && (
            <div className="flex items-center gap-2.5">
              <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-gradient-to-br from-blue-600 to-violet-600 text-white">
                <Sparkles className="h-4 w-4" />
              </div>
              <div>
                <span className="text-sm font-semibold tracking-tight text-white">DevMind</span>
                <span className="ml-1 text-xs font-medium text-blue-400">AI</span>
              </div>
            </div>
          )}
          <button
            onClick={() => setSidebarOpen(!sidebarOpen)}
            className="rounded-md p-1.5 text-slate-400 hover:bg-[#181C27] hover:text-slate-200"
            aria-label="Toggle sidebar"
          >
            <Menu className="h-4 w-4" />
          </button>
        </div>

        <nav className="flex-1 space-y-5 overflow-y-auto px-2.5 py-4">
          {NAV_SECTIONS.map((section) => (
            <div key={section.label}>
              {sidebarOpen && (
                <div className="mb-1.5 px-2.5 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                  {section.label}
                </div>
              )}
              <div className="space-y-0.5">
                {section.items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      end={item.to === "/"}
                      className={({ isActive }) =>
                        cn(
                          "flex items-center gap-2.5 rounded-lg px-2.5 py-1.5 text-[13px] font-medium transition-colors",
                          isActive
                            ? "bg-blue-600/15 text-blue-400 border border-blue-500/20"
                            : "text-slate-400 hover:bg-[#181C27] hover:text-slate-200 border border-transparent"
                        )
                      }
                    >
                      <Icon className="h-4 w-4 shrink-0" />
                      {sidebarOpen && <span className="truncate">{item.label}</span>}
                    </NavLink>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        <div className="border-t border-[#222736] p-3">
          {sidebarOpen ? (
            <div className="flex items-center justify-between">
              <div className="min-w-0">
                <div className="truncate text-xs font-medium text-slate-200">{user?.username || "Engineer"}</div>
                <div className="truncate text-[11px] text-slate-500">{user?.email}</div>
              </div>
              <button
                onClick={handleLogout}
                className="rounded-md p-1.5 text-slate-400 hover:bg-[#181C27] hover:text-rose-400"
                title="Sign out"
              >
                <LogOut className="h-4 w-4" />
              </button>
            </div>
          ) : (
            <button
              onClick={handleLogout}
              className="mx-auto flex rounded-md p-1.5 text-slate-400 hover:bg-[#181C27] hover:text-rose-400"
              title="Sign out"
            >
              <LogOut className="h-4 w-4" />
            </button>
          )}
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex flex-1 flex-col overflow-hidden">
        <header className="flex h-14 items-center justify-between border-b border-[#222736] bg-[#0F1219]/80 px-6 backdrop-blur">
          <div className="flex items-center gap-3">
            <span className="text-xs font-medium text-slate-400">Active Repository:</span>
            <div className="relative">
              <select
                value={activeRepoId || ""}
                onChange={(e) => setActiveRepoId(e.target.value || null)}
                className="appearance-none rounded-lg border border-[#2E3548] bg-[#12151E] py-1.5 pl-3 pr-8 text-xs font-medium text-slate-200 focus:border-blue-500 focus:outline-none"
              >
                <option value="">All Repositories</option>
                {repos.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.name} ({r.primaryLanguage})
                  </option>
                ))}
              </select>
              <ChevronDown className="pointer-events-none absolute right-2.5 top-2 h-3.5 w-3.5 text-slate-400" />
            </div>
          </div>

          <div className="flex items-center gap-3">
            <Badge tone={systemStatus?.aiEngine?.status === "UP" ? "emerald" : "amber"}>
              AI Engine: {systemStatus?.aiEngine?.status || "CHECKING"}
            </Badge>
            <NavLink to="/notifications" className="relative rounded-lg border border-[#222736] bg-[#12151E] p-2 text-slate-300 hover:bg-[#181C27]">
              <Bell className="h-4 w-4" />
              {(notifData?.unreadCount || 0) > 0 && (
                <span className="absolute -right-1 -top-1 flex h-4 w-4 items-center justify-center rounded-full bg-blue-600 text-[10px] font-bold text-white">
                  {notifData?.unreadCount}
                </span>
              )}
            </NavLink>
            <button
              onClick={() => setRightAiOpen(!rightAiOpen)}
              className={cn(
                "flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition-colors",
                rightAiOpen
                  ? "border-blue-500/40 bg-blue-600/15 text-blue-300"
                  : "border-[#222736] bg-[#12151E] text-slate-300 hover:bg-[#181C27]"
              )}
            >
              <Bot className="h-3.5 w-3.5" />
              AI Agent
            </button>
          </div>
        </header>

        <div className="flex flex-1 overflow-hidden">
          <main className="flex-1 overflow-y-auto p-6">
            <Outlet />
          </main>
          {rightAiOpen && (
            <aside className="w-96 shrink-0 border-l border-[#222736]">
              <RightAiPanel />
            </aside>
          )}
        </div>
      </div>
    </div>
  );
}
