import { NavLink } from "react-router-dom";
import {
  ChartLine, Sparkle, Target, ListMagnifyingGlass, Pulse,
  Wallet, ShieldCheck, Plugs, GearSix, Robot, Broadcast
} from "@phosphor-icons/react";
import { NAV } from "@/constants/testIds";

const links = [
  { key: "dashboard", to: "/", label: "Dashboard", Icon: Pulse },
  { key: "options", to: "/options", label: "Option Chain", Icon: Target },
  { key: "charts", to: "/charts", label: "Charts", Icon: ChartLine },
  { key: "scanners", to: "/scanners", label: "Scanners", Icon: ListMagnifyingGlass },
  { key: "strategies", to: "/strategies", label: "Strategies", Icon: Sparkle },
  { key: "portfolio", to: "/portfolio", label: "Portfolio", Icon: Wallet },
  { key: "brokers", to: "/brokers", label: "Brokers", Icon: Plugs },
  { key: "fyers", to: "/fyers", label: "Fyers Live", Icon: Broadcast },
  { key: "risk", to: "/risk", label: "Risk", Icon: ShieldCheck },
  { key: "ai", to: "/ai", label: "AI Assistant", Icon: Robot },
  { key: "settings", to: "/settings", label: "Settings", Icon: GearSix },
];

export default function Sidebar() {
  return (
    <aside data-testid={NAV.sidebar} className="w-56 shrink-0 border-r border-border bg-card flex flex-col">
      <div className="h-12 border-b border-border px-4 flex items-center gap-2">
        <div className="w-7 h-7 bg-primary/15 border border-primary/40 flex items-center justify-center">
          <span className="text-primary font-bold text-sm">A</span>
        </div>
        <div className="leading-tight">
          <div className="text-[13px] font-bold tracking-tight">ALGOTRADE</div>
          <div className="text-[9px] text-muted-foreground tracking-widest uppercase">India Terminal</div>
        </div>
      </div>
      <nav className="flex-1 py-2 overflow-y-auto scrollbar-thin">
        {links.map(({ key, to, label, Icon }) => (
          <NavLink
            key={key}
            to={to}
            end={to === "/"}
            data-testid={NAV.link(key)}
            className={({ isActive }) =>
              `flex items-center gap-3 px-4 py-2 text-[13px] border-l-2 transition-colors duration-75 ${
                isActive
                  ? "border-primary bg-secondary text-foreground"
                  : "border-transparent text-muted-foreground hover:text-foreground hover:bg-secondary/50"
              }`
            }
          >
            <Icon size={16} weight="duotone" />
            <span>{label}</span>
          </NavLink>
        ))}
      </nav>
      <div className="border-t border-border p-3 text-[10px] text-muted-foreground">
        <div className="overline mb-1">Build</div>
        <div className="num">v1.0.0-mvp · NSE/BSE</div>
      </div>
    </aside>
  );
}
