import { useEffect, useMemo, useState, useRef } from "react";
import api from "@/lib/api";
import useLiveTicks from "@/hooks/useLiveTicks";
import { formatNum, formatPct, signClass } from "@/lib/format";
import { TICKER } from "@/constants/testIds";

const INDEX_SYMBOLS = ["NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX", "MIDCPNIFTY", "INDIAVIX"];

export default function TickerStrip() {
  const [seed, setSeed] = useState([]);  // initial REST snapshot
  const symbols = useMemo(() => INDEX_SYMBOLS, []);
  const { ticks, status } = useLiveTicks(symbols);

  // Initial REST snapshot to populate before WS delivers first tick
  useEffect(() => {
    let on = true;
    api.get("/market/indices").then(({ data }) => { if (on) setSeed(data); }).catch(() => {});
    return () => { on = false; };
  }, []);

  // Merge: WS tick override REST snapshot
  const merged = useMemo(() => {
    return INDEX_SYMBOLS.map((sym) => {
      const tick = ticks[sym];
      const base = seed.find((s) => s.symbol === sym);
      if (tick) {
        return {
          symbol: sym,
          ltp: tick.ltp,
          change: tick.change,
          change_pct: tick.change_pct,
          _source: tick.source,
        };
      }
      return base;
    }).filter(Boolean);
  }, [ticks, seed]);

  if (!merged.length) {
    return (
      <div className="h-9 border-b border-border bg-card flex items-center px-4">
        <span className="overline">Loading market data…</span>
      </div>
    );
  }

  const doubled = [...merged, ...merged];

  return (
    <div data-testid={TICKER.strip} className="h-9 border-b border-border bg-card overflow-hidden relative">
      <div className="absolute top-0 right-2 z-10 flex items-center gap-1 h-9">
        <span className={`w-1.5 h-1.5 rounded-full ${status === "open" ? "bg-bullish animate-pulse" : "bg-bearish"}`} />
        <span className="overline">{status === "open" ? "WS LIVE" : "WS OFF"}</span>
      </div>
      <div className="ticker-marquee flex items-center gap-8 h-full whitespace-nowrap absolute left-0">
        {doubled.map((it, idx) => {
          const up = it.change >= 0;
          return (
            <div
              key={`${it.symbol}-${idx}`}
              data-testid={TICKER.item(it.symbol)}
              className="flex items-center gap-2 px-2"
            >
              <span className="text-[11px] font-semibold text-foreground/90 tracking-wider">
                {it.symbol}
              </span>
              <span className="num text-[12px] text-foreground">{formatNum(it.ltp)}</span>
              <span className={`num text-[11px] ${signClass(it.change)}`}>
                {up ? "▲" : "▼"} {formatNum(Math.abs(it.change))} ({formatPct(it.change_pct)})
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
