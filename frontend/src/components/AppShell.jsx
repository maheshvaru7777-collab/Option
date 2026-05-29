import { useState } from "react";
import { Outlet } from "react-router-dom";
import Sidebar from "@/components/Sidebar";
import TopBar from "@/components/TopBar";
import TickerStrip from "@/components/TickerStrip";
import AIAssistantDrawer from "@/components/AIAssistantDrawer";

export default function AppShell() {
  const [aiOpen, setAiOpen] = useState(false);
  return (
    <div className="h-screen w-screen flex flex-col bg-background overflow-hidden">
      <TickerStrip />
      <div className="flex-1 flex overflow-hidden">
        <Sidebar />
        <div className="flex-1 flex flex-col overflow-hidden">
          <TopBar onAIToggle={() => setAiOpen(true)} />
          <main className="flex-1 overflow-auto scrollbar-thin p-3">
            <Outlet />
          </main>
        </div>
      </div>
      <AIAssistantDrawer open={aiOpen} onClose={() => setAiOpen(false)} />
    </div>
  );
}
