import { create } from "zustand";
import { persist } from "zustand/middleware";

export interface UserProfile {
  id: string;
  email: string;
  username: string;
  fullName: string;
  role: string;
}

interface AppState {
  accessToken: string | null;
  refreshToken: string | null;
  user: UserProfile | null;
  activeRepoId: string | null;
  llmProvider: "groq" | "gemini" | "openai" | "anthropic";
  llmApiKey: string;
  setAuth: (accessToken: string, refreshToken: string, user: UserProfile) => void;
  clearAuth: () => void;
  setActiveRepoId: (id: string | null) => void;
  setLlmConfig: (provider: "groq" | "gemini" | "openai" | "anthropic", apiKey: string) => void;
}

export const useAppStore = create<AppState>()(
  persist(
    (set) => ({
      accessToken: null,
      refreshToken: null,
      user: null,
      activeRepoId: null,
      llmProvider: "groq",
      llmApiKey: "",
      setAuth: (accessToken, refreshToken, user) => set({ accessToken, refreshToken, user }),
      clearAuth: () => set({ accessToken: null, refreshToken: null, user: null, activeRepoId: null }),
      setActiveRepoId: (activeRepoId) => set({ activeRepoId }),
      setLlmConfig: (llmProvider, llmApiKey) => set({ llmProvider, llmApiKey }),
    }),
    {
      name: "devmind-store",
      partialize: (state) => ({
        accessToken: state.accessToken,
        refreshToken: state.refreshToken,
        user: state.user,
        activeRepoId: state.activeRepoId,
        llmProvider: state.llmProvider,
      }),
    }
  )
);
