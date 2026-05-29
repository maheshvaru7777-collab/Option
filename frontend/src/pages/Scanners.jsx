import { useEffect, useState } from "react";
import api from "@/lib/api";
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";
import { formatNum, formatPct, formatCompact, signClass } from "@/lib/format";
import { Lightning } from "@phosphor-icons/react";
import { SCANNER } from "@/constants/testIds";

const SCANNERS = [
  { key: "breakout", label: "Breakouts" },
  { key: "breakdown", label: "Breakdowns" },
  { key: "oi_spike", label: "OI Spike" },
  { key: "volume_spike", label: "Volume Spike" },
  { key: "momentum", label: "Momentum" },
  { key: "smart_money", label: "Smart Money" },
];

export default function Scanners() {
  const [active, setActive] = useState("breakout");
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(false);

  const load = async (key) => {
    setLoading(true);
    try {
      const { data } = await api.get(`/market/scanner/${key}`);
      setResults(data.results);
    } catch (_) {}
    setLoading(false);
  };

  useEffect(() => {
    load(active);
    const t = setInterval(() => load(active), 8000);
    return () => clearInterval(t);
  }, [active]);

  return (
    <div className="space-y-3">
      <div className="panel">
        <div className="panel-header">
          <span className="text-[13px] font-semibold">Market Scanners</span>
          <span className="overline">Real-time filters</span>
        </div>
        <Tabs value={active} onValueChange={setActive}>
          <TabsList data-testid={SCANNER.tabs} className="bg-card border-b border-border rounded-none h-auto p-0 w-full justify-start">
            {SCANNERS.map((s) => (
              <TabsTrigger
                key={s.key}
                value={s.key}
                className="rounded-none h-10 px-4 text-[12px] data-[state=active]:bg-secondary data-[state=active]:border-b-2 data-[state=active]:border-primary"
              >
                {s.label}
              </TabsTrigger>
            ))}
          </TabsList>

          {SCANNERS.map((s) => (
            <TabsContent key={s.key} value={s.key} className="m-0">
              <div className="overflow-auto max-h-[640px] scrollbar-thin">
                <table className="w-full text-[12px]">
                  <thead className="sticky top-0 bg-card border-b border-border">
                    <tr className="text-left">
                      <th className="overline px-3 py-2">Rank</th>
                      <th className="overline px-3 py-2">Symbol</th>
                      <th className="overline px-3 py-2 text-right">LTP</th>
                      <th className="overline px-3 py-2 text-right">Chg %</th>
                      <th className="overline px-3 py-2 text-right">Volume</th>
                      <th className="overline px-3 py-2 text-right">RSI</th>
                      <th className="overline px-3 py-2">Signal</th>
                      <th className="overline px-3 py-2 text-right">Score</th>
                    </tr>
                  </thead>
                  <tbody>
                    {results.map((r, i) => (
                      <tr key={r.symbol} className="border-b border-border/40 hover:bg-secondary/40">
                        <td className="px-3 py-1.5 num text-muted-foreground">#{i + 1}</td>
                        <td className="px-3 py-1.5 font-semibold">{r.symbol}</td>
                        <td className="px-3 py-1.5 text-right num">{formatNum(r.ltp)}</td>
                        <td className={`px-3 py-1.5 text-right num ${signClass(r.change_pct)}`}>{formatPct(r.change_pct)}</td>
                        <td className="px-3 py-1.5 text-right num text-muted-foreground">{formatCompact(r.volume)}</td>
                        <td className={`px-3 py-1.5 text-right num ${r.rsi > 70 ? "text-bearish" : r.rsi < 30 ? "text-bullish" : "text-foreground"}`}>{r.rsi}</td>
                        <td className="px-3 py-1.5 text-[11px] text-muted-foreground flex items-center gap-1">
                          <Lightning size={12} weight="fill" className="text-warning text-[hsl(var(--ai-accent))]" />
                          {r.signal}
                        </td>
                        <td className="px-3 py-1.5 text-right num font-bold text-primary">{r.score}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {loading && results.length === 0 && (
                  <div className="px-3 py-6 text-center text-[12px] text-muted-foreground">Scanning markets…</div>
                )}
              </div>
            </TabsContent>
          ))}
        </Tabs>
      </div>
    </div>
  );
}
