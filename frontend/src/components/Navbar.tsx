import { History, Mic, Moon, Sun } from "lucide-react";

interface NavbarProps {
  activeTab: "live" | "history";
  onTabChange: (tab: "live" | "history") => void;
  darkMode: boolean;
  onToggleDark: () => void;
  provider?: string;
}

export function Navbar({
  activeTab,
  onTabChange,
  darkMode,
  onToggleDark,
  provider,
}: NavbarProps) {
  return (
    <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/80 backdrop-blur dark:border-slate-800 dark:bg-slate-950/80">
      <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3 sm:px-6">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-sm">
            <Mic className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-base font-semibold tracking-tight sm:text-lg">
              VoiceScript
            </h1>
            <p className="hidden text-xs text-slate-500 dark:text-slate-400 sm:block">
              Real-time Hinglish Speech-to-Text
            </p>
          </div>
        </div>

        <nav className="flex items-center gap-1 rounded-xl bg-slate-100 p-1 dark:bg-slate-900">
          <button
            type="button"
            onClick={() => onTabChange("live")}
            className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition ${
              activeTab === "live"
                ? "bg-white text-indigo-600 shadow-sm dark:bg-slate-800 dark:text-indigo-400"
                : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100"
            }`}
          >
            <Mic className="h-4 w-4" />
            <span>Live</span>
          </button>
          <button
            type="button"
            onClick={() => onTabChange("history")}
            className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition ${
              activeTab === "history"
                ? "bg-white text-indigo-600 shadow-sm dark:bg-slate-800 dark:text-indigo-400"
                : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100"
            }`}
          >
            <History className="h-4 w-4" />
            <span>History</span>
          </button>
        </nav>

        <div className="flex items-center gap-2">
          {provider && (
            <span className="hidden rounded-full border border-slate-200 bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300 sm:inline-flex">
              {provider}
            </span>
          )}
          <button
            type="button"
            onClick={onToggleDark}
            aria-label="Toggle color theme"
            className="rounded-lg border border-slate-200 p-2 text-slate-600 transition hover:bg-slate-100 dark:border-slate-800 dark:text-slate-300 dark:hover:bg-slate-900"
          >
            {darkMode ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>
        </div>
      </div>
    </header>
  );
}
