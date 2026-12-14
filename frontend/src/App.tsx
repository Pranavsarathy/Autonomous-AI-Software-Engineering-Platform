import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useAppStore } from "@/store/useAppStore";
import { AppShell } from "@/components/layout/AppShell";
import { AuthPage } from "@/pages/AuthPage";
import { OverviewPage } from "@/pages/OverviewPage";
import { RepositoriesPage } from "@/pages/RepositoriesPage";
import { ExplorerPage } from "@/pages/ExplorerPage";
import { AssistantPage } from "@/pages/AssistantPage";
import { AgentsPage } from "@/pages/AgentsPage";
import { CodeIntelligencePage } from "@/pages/IntelligencePages";
import { FixesPage } from "@/pages/FixesPage";
import { DocumentationPage, PullRequestsPage, TestsPage } from "@/pages/TestsAndPrPages";
import { ApiConfigPage, HistoryPage, IntegrationsPage, NotificationsPage, ProfilePage } from "@/pages/SystemPages";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const accessToken = useAppStore((s) => s.accessToken);
  if (!accessToken) {
    return <Navigate to="/auth" replace />;
  }
  return <>{children}</>;
}

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route path="/auth" element={<AuthPage />} />
          <Route
            path="/"
            element={
              <ProtectedRoute>
                <AppShell />
              </ProtectedRoute>
            }
          >
            <Route index element={<OverviewPage />} />
            <Route path="repositories" element={<RepositoriesPage />} />
            <Route path="explorer" element={<ExplorerPage />} />
            <Route path="assistant" element={<AssistantPage />} />
            <Route path="agents" element={<AgentsPage mode="agents" />} />
            <Route path="orchestration" element={<AgentsPage mode="orchestration" />} />
            <Route path="tasks" element={<AgentsPage mode="tasks" />} />
            <Route path="code-review" element={<CodeIntelligencePage mode="review" />} />
            <Route path="bugs" element={<CodeIntelligencePage mode="bugs" />} />
            <Route path="security" element={<CodeIntelligencePage mode="security" />} />
            <Route path="performance" element={<CodeIntelligencePage mode="performance" />} />
            <Route path="architecture" element={<CodeIntelligencePage mode="architecture" />} />
            <Route path="fixes" element={<FixesPage />} />
            <Route path="tests/generate" element={<TestsPage mode="generate" />} />
            <Route path="tests/execute" element={<TestsPage mode="execute" />} />
            <Route path="pull-requests" element={<PullRequestsPage />} />
            <Route path="documentation" element={<DocumentationPage />} />
            <Route path="analytics" element={<OverviewPage />} />
            <Route path="history" element={<HistoryPage />} />
            <Route path="notifications" element={<NotificationsPage />} />
            <Route path="integrations" element={<IntegrationsPage />} />
            <Route path="settings" element={<ApiConfigPage />} />
            <Route path="api-config" element={<ApiConfigPage />} />
            <Route path="profile" element={<ProfilePage />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  );
}

export default App;
