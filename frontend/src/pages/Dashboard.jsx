import { useEffect, useState } from "react";
import api from "@/lib/api";
import { formatINR, formatNum, formatPct, formatCompact, signClass } from "@/lib/format";
import { ArrowUp, ArrowDown, TrendUp, TrendDown, CurrencyInr } from "@phosphor-icons/react";
import { DASH } from "@/constants/testIds";

function StatCard({ label, value, sub, accent, Icon }) {
  return (
    <div className="panel p-3">
      <div className="flex items-center justify-between">
        <span className="overline">{label}</span>
        {Icon && <Icon size={14} weight="duotone" className="text-muted-foreground" />}
      </div>
      <div className={`text-xl font-bold num mt-1 ${accent || ""}`}>{value}</div>
      {sub && <div className="text-[11px] text-muted-foreground mt-0.5">{sub}</div>}
    </div>
  );
}

function IndexCard({ idx }) {
  const up = idx.change >= 0;
  return (
    <div className="panel p-3">
      <div className="flex items-center justify-between">
        <span className="text-[11px] font-semibold tracking-wider">{idx.symbol}</span>
        <span className={`text-[10px] flex items-center gap-0.5 ${signClass(idx.change)}`}>
          {up ? <ArrowUp size={10} weight="bold" /> : <ArrowDown size={10} weight="bold" />}
          {formatPct(idx.change_pct)}
        </span>
      </div>
      <div className="text-lg font-bold num mt-1">{formatNum(idx.ltp)}</div>
      <div className={`text-[11px] num ${signClass(idx.change)}`}>
        {up ? "+" : ""}{formatNum(idx.change)}
      </div>
      <div className="flex justify-between text-[10px] text-muted-foreground mt-1 num">
        <span>H {formatNum(idx.high)}</span>
        <span>L {formatNum(idx.low)}</span>
      </div>
    </div>
  );
}

export default function Dashboard() {
  const [indices, setIndices] = useState([]);
  const [watchlist, setWatchlist] = useState([]);
  const [summary, setSummary] = useState(null);
  const [positions, setPositions] = useState([]);
  const [sectors, setSectors] = useState([]);

  useEffect(() => {
    let on = true;
    const load = async () => {
      try {
        const [i, w, s, p, sec] = await Promise.all([
          api.get("/market/indices"),
          api.get("/market/watchlist"),
          api.get("/portfolio/summary"),
          api.get("/portfolio/positions"),
          api.get("/market/sectors"),
        ]);
        if (!on) return;
        setIndices(i.data);
        setWatchlist(w.data);
        setSummary(s.data);
        setPositions(p.data);
        setSectors(sec.data);
      } catch (_) {}
    };
    load();
    const t = setInterval(load, 5000);
    return () => { on = false; clearInterval(t); };
  }, []);

  return (
    <div data-testid={DASH.root} className="space-y-3">
      {/* Indices grid */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-2">
        {indices.map((idx) => <IndexCard key={idx.symbol} idx={idx} />)}
      </div>

      {/* P&L summary */}
      <div data-testid={DASH.pnlCard} className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-2">
        <StatCard
          label="Total P&L"
          value={summary ? formatINR(summary.total_pnl) : "—"}
          accent={signClass(summary?.total_pnl)}
          Icon={CurrencyInr}
        />
        <StatCard label="Realized" value={summary ? formatINR(summary.realized_pnl) : "—"} accent={signClass(summary?.realized_pnl)} />
        <StatCard label="Unrealized" value={summary ? formatINR(summary.unrealized_pnl) : "—"} accent={signClass(summary?.unrealized_pnl)} />
        <StatCard label="Available Margin" value={summary ? formatINR(summary.available_margin) : "—"} />
        <StatCard label="Used Margin" value={summary ? formatINR(summary.used_margin) : "—"} />
        <StatCard label="Open Positions" value={summary?.open_positions ?? "—"} sub={`${summary?.orders_today ?? 0} orders today`} />
      </div>

      {/* Two-column: Market Watch + Positions */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-3">
        <div data-testid={DASH.marketWatch} className="panel lg:col-span-2">
          <div className="panel-header">
            <div className="flex items-center gap-2">
              <span className="text-[13px] font-semibold">Market Watch</span>
              <span className="overline">NSE Top Stocks</span>
            </div>
            <span className="text-[10px] text-muted-foreground num">{watchlist.length} symbols</span>
          </div>
          <div className="overflow-auto max-h-[420px] scrollbar-thin">
            <table className="w-full text-[12px]">
              <thead className="sticky top-0 bg-card border-b border-border">
                <tr className="text-left">
                  <th className="overline px-3 py-2">Symbol</th>
                  <th className="overline px-3 py-2 text-right">LTP</th>
                  <th className="overline px-3 py-2 text-right">Chg %</th>
                  <th className="overline px-3 py-2 text-right">Volume</th>
                  <th className="overline px-3 py-2 text-right">H / L</th>
                </tr>
              </thead>
              <tbody>
                {watchlist.map((row) => (
                  <tr key={row.symbol} className="border-b border-border/40 hover:bg-secondary/40">
                    <td className="px-3 py-1.5 font-semibold text-[12px]">{row.symbol}</td>
                    <td className="px-3 py-1.5 text-right num">{formatNum(row.ltp)}</td>
                    <td className={`px-3 py-1.5 text-right num ${signClass(row.change)}`}>
                      {formatPct(row.change_pct)}
                    </td>
                    <td className="px-3 py-1.5 text-right num text-muted-foreground">
                      {formatCompact(row.volume)}
                    </td>
                    <td className="px-3 py-1.5 text-right num text-muted-foreground">
                      {formatNum(row.high)} / {formatNum(row.low)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="panel">
          <div className="panel-header">
            <span className="text-[13px] font-semibold">Sector Heatmap</span>
            <span className="overline">Live</span>
          </div>
          <div className="p-2 grid grid-cols-2 gap-1.5">
            {sectors.map((s) => {
              const intensity = Math.min(Math.abs(s.change_pct) / 2.5, 1);
              const bg = s.change_pct >= 0
                ? `rgba(16, 185, 129, ${0.12 + intensity * 0.5})`
                : `rgba(239, 68, 68, ${0.12 + intensity * 0.5})`;
              return (
                <div
                  key={s.name}
                  className="border border-border p-2 transition-colors"
                  style={{ backgroundColor: bg }}
                >
                  <div className="text-[10px] font-semibold leading-tight">{s.name}</div>
                  <div className={`text-sm font-bold num mt-0.5 ${signClass(s.change_pct)}`}>
                    {formatPct(s.change_pct)}
                  </div>
                  <div className="text-[9px] text-muted-foreground mt-0.5 num">
                    A {s.advances} · D {s.declines}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* Positions table */}
      <div data-testid={DASH.positions} className="panel">
        <div className="panel-header">
          <span className="text-[13px] font-semibold">Open Positions</span>
          <span className="overline">{positions.length} positions</span>
        </div>
        {positions.length === 0 ? (
          <div className="px-3 py-6 text-[12px] text-muted-foreground text-center">
            No open positions. Place an order from the order panel or activate a strategy.
          </div>
        ) : (
          <div className="overflow-auto max-h-[260px] scrollbar-thin">
            <table className="w-full text-[12px]">
              <thead className="sticky top-0 bg-card border-b border-border">
                <tr className="text-left">
                  <th className="overline px-3 py-2">Symbol</th>
                  <th className="overline px-3 py-2">Side</th>
                  <th className="overline px-3 py-2 text-right">Qty</th>
                  <th className="overline px-3 py-2 text-right">Avg</th>
                  <th className="overline px-3 py-2 text-right">LTP</th>
                  <th className="overline px-3 py-2 text-right">P&L</th>
                  <th className="overline px-3 py-2 text-right">P&L %</th>
                </tr>
              </thead>
              <tbody>
                {positions.map((p) => (
                  <tr key={p.id} className="border-b border-border/40 hover:bg-secondary/40">
                    <td className="px-3 py-1.5 font-semibold">{p.symbol}</td>
                    <td className="px-3 py-1.5">
                      <span className={`text-[10px] px-1.5 py-0.5 border ${p.side === "BUY" ? "border-bullish text-bullish" : "border-bearish text-bearish"}`}>
                        {p.side}
                      </span>
                    </td>
                    <td className="px-3 py-1.5 text-right num">{p.qty}</td>
                    <td className="px-3 py-1.5 text-right num">{formatNum(p.avg_price)}</td>
                    <td className="px-3 py-1.5 text-right num">{formatNum(p.ltp)}</td>
                    <td className={`px-3 py-1.5 text-right num font-semibold ${signClass(p.unrealized_pnl)}`}>
                      {formatINR(p.unrealized_pnl)}
                    </td>
                    <td className={`px-3 py-1.5 text-right num ${signClass(p.unrealized_pct)}`}>
                      {formatPct(p.unrealized_pct)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
