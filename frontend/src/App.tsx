import { useEffect, useState } from "react";
import { fetchHealth } from "./api/client";
import { Navbar } from "./components/Navbar";
import { DashboardPage } from "./pages/DashboardPage";
import { LivePage } from "./pages/LivePage";

export function App() {
  const [activeTab, setActiveTab] = useState<"live" | "history">("live");
  const [darkMode, setDarkMode] = useState<boolean>(() => {
    const saved = localStorage.getItem("theme");
    return saved ? saved === "dark" : true;
  });
  const [provider, setProvider] = useState<string>("");

  useEffect(() => {
    const root = document.documentElement;
    if (darkMode) {
      root.classList.add("dark");
      localStorage.setItem("theme", "dark");
    } else {
      root.classList.remove("dark");
      localStorage.setItem("theme", "light");
    }
  }, [darkMode]);

  useEffect(() => {
    fetchHealth()
      .then((h) => setProvider(h.provider))
      .catch(() => {});
  }, []);

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 transition-colors dark:bg-slate-950 dark:text-slate-100">
      <Navbar
        activeTab={activeTab}
        onTabChange={setActiveTab}
        darkMode={darkMode}
        onToggleDark={() => setDarkMode((d) => !d)}
        provider={provider}
      />

      <main className="px-4 py-6 sm:px-6 sm:py-8">
        {activeTab === "live" ? (
          <LivePage
            onViewHistory={() => setActiveTab("history")}
            onProviderDetected={(p) => setProvider(p)}
          />
        ) : (
          <DashboardPage />
        )}
      </main>
    </div>
  );
}

export default App;
