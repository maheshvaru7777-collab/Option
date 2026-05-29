import { useEffect, useState } from "react";
import api from "@/lib/api";
import { useAuth } from "@/contexts/AuthContext";
import { Robot, SignOut, CircleNotch, Lightning, Broadcast } from "@phosphor-icons/react";
import { Button } from "@/components/ui/button";
import { formatINR, signClass } from "@/lib/format";
import { NAV } from "@/constants/testIds";
import { Link } from "react-router-dom";

export default function TopBar({ onAIToggle }) {
  const { user, logout } = useAuth();
  const [status, setStatus] = useState({ status: "—", ist_time: "--:--" });
  const [pnl, setPnl] = useState(null);
  const [fyers, setFyers] = useState(null);

  useEffect(() => {
    let on = true;
    const load = async () => {
      try {
        const [s, p, f] = await Promise.all([
          api.get("/market/status"),
          api.get("/portfolio/summary"),
          api.get("/fyers/status"),
        ]);
        if (!on) return;
        setStatus(s.data);
        setPnl(p.data);
        setFyers(f.data);
      } catch (_) {}
    };
    load();
    const t = setInterval(load, 5000);
    return () => { on = false; clearInterval(t); };
  }, []);

  return (
    <header className="h-12 border-b border-border bg-card flex items-center px-4 gap-4">
      <div className="flex items-center gap-2">
        <span className={`inline-block w-1.5 h-1.5 ${status.status === "OPEN" ? "bg-bullish" : "bg-bearish"} animate-pulse`} />
        <span className="overline">{status.status}</span>
        <span className="text-[11px] text-muted-foreground num">IST {status.ist_time}</span>
      </div>
      <Link to="/fyers" className="group">
        <div className={`flex items-center gap-1.5 px-2 py-1 border ${fyers?.connected ? "border-bullish/40 bg-bullish/5" : "border-[hsl(var(--ai-accent))]/40 bg-[hsl(var(--ai-accent))]/5"} hover:bg-secondary/50 transition-colors duration-75`}>
          <Broadcast size={11} weight="duotone" className={fyers?.connected ? "text-bullish" : "text-[hsl(var(--ai-accent))]"} />
          <span className={`text-[10px] font-bold tracking-wider ${fyers?.connected ? "text-bullish" : "text-[hsl(var(--ai-accent))]"}`}>
            {fyers?.connected ? "FYERS · LIVE" : "FYERS · SIM"}
          </span>
        </div>
      </Link>
      <div className="h-6 w-px bg-border" />
      <div className="flex items-center gap-4">
        <div>
          <div className="overline">Total P&L</div>
          <div className={`text-sm font-semibold num ${signClass(pnl?.total_pnl)}`}>
            {pnl ? formatINR(pnl.total_pnl) : "—"}
          </div>
        </div>
        <div className="hidden md:block">
          <div className="overline">Available</div>
          <div className="text-sm num text-foreground">{pnl ? formatINR(pnl.available_margin) : "—"}</div>
        </div>
        <div className="hidden md:block">
          <div className="overline">Open Pos</div>
          <div className="text-sm num text-foreground">{pnl?.open_positions ?? "—"}</div>
        </div>
      </div>
      <div className="flex-1" />
      <Button
        data-testid={NAV.aiToggleBtn}
        size="sm"
        variant="outline"
        onClick={onAIToggle}
        className="border-[hsl(var(--ai-accent))]/50 text-[hsl(var(--ai-accent))] hover:bg-[hsl(var(--ai-accent))]/10 rounded-none"
      >
        <Robot size={16} weight="duotone" className="mr-1.5" />
        AI Assistant
      </Button>
      <div className="flex items-center gap-2 pl-3 border-l border-border">
        <div className="w-7 h-7 bg-primary/15 border border-primary/30 flex items-center justify-center">
          <span className="text-[11px] font-bold text-primary">
            {(user?.name || "U").slice(0, 1).toUpperCase()}
          </span>
        </div>
        <div className="hidden md:block leading-tight">
          <div className="text-[12px] font-medium">{user?.name || "Trader"}</div>
          <div className="text-[10px] text-muted-foreground">{user?.email}</div>
        </div>
        <Button
          data-testid={NAV.logoutBtn}
          size="sm"
          variant="ghost"
          onClick={logout}
          className="rounded-none"
        >
          <SignOut size={16} />
        </Button>
      </div>
    </header>
  );
}
