import { useEffect, useState, useRef } from "react";
import api from "@/lib/api";
import { formatNum, formatPct, signClass } from "@/lib/format";
import { TICKER } from "@/constants/testIds";

const POLL_MS = 4000;

export default function TickerStrip() {
  const [items, setItems] = useState([]);
  const prevRef = useRef({});

  useEffect(() => {
    let active = true;
    const load = async () => {
      try {
        const { data } = await api.get("/market/indices");
        if (!active) return;
        setItems(data);
        const map = {};
        data.forEach((d) => (map[d.symbol] = d.ltp));
        prevRef.current = map;
      } catch (e) {
        // ignore
      }
    };
    load();
    const t = setInterval(load, POLL_MS);
    return () => { active = false; clearInterval(t); };
  }, []);

  if (!items.length) {
    return (
      <div className="h-9 border-b border-border bg-card flex items-center px-4">
        <span className="overline">Loading market data…</span>
      </div>
    );
  }

  const doubled = [...items, ...items];

  return (
    <div data-testid={TICKER.strip} className="h-9 border-b border-border bg-card overflow-hidden relative">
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
