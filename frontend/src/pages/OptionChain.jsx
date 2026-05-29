import { useEffect, useState } from "react";
import api from "@/lib/api";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Button } from "@/components/ui/button";
import { ArrowsClockwise } from "@phosphor-icons/react";
import { formatNum, formatCompact, signClass, formatPct } from "@/lib/format";
import { OPTION } from "@/constants/testIds";

const SYMBOLS = ["NIFTY", "BANKNIFTY", "FINNIFTY"];

export default function OptionChain() {
  const [symbol, setSymbol] = useState("NIFTY");
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);

  const load = async (sym) => {
    setLoading(true);
    try {
      const { data } = await api.get("/market/option-chain", { params: { symbol: sym } });
      setData(data);
    } catch (_) {}
    setLoading(false);
  };

  useEffect(() => {
    load(symbol);
    const t = setInterval(() => load(symbol), 8000);
    return () => clearInterval(t);
  }, [symbol]);

  const maxOI = data
    ? Math.max(...data.chain.map((r) => Math.max(r.ce.oi, r.pe.oi)))
    : 1;

  return (
    <div className="space-y-3">
      {/* Header strip */}
      <div className="grid grid-cols-2 md:grid-cols-6 gap-2">
        <div className="panel p-3">
          <div className="overline">Symbol</div>
          <Select value={symbol} onValueChange={setSymbol}>
            <SelectTrigger
              data-testid={OPTION.symbolSelect}
              className="bg-secondary border-border rounded-none h-9 text-sm font-bold mt-1"
            >
              <SelectValue />
            </SelectTrigger>
            <SelectContent className="bg-card border-border rounded-none">
              {SYMBOLS.map((s) => (
                <SelectItem key={s} value={s} className="text-sm">{s}</SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
        <div className="panel p-3">
          <div className="overline">Spot</div>
          <div className="text-lg font-bold num">{data ? formatNum(data.spot) : "—"}</div>
        </div>
        <div className="panel p-3">
          <div className="overline">ATM Strike</div>
          <div className="text-lg font-bold num text-primary">{data?.atm ?? "—"}</div>
        </div>
        <div className="panel p-3">
          <div className="overline">PCR</div>
          <div className={`text-lg font-bold num ${data && data.pcr > 1 ? "text-bullish" : "text-bearish"}`}>
            {data?.pcr ?? "—"}
          </div>
        </div>
        <div className="panel p-3">
          <div className="overline">Max Pain</div>
          <div className="text-lg font-bold num text-[hsl(var(--ai-accent))]">{data?.max_pain ?? "—"}</div>
        </div>
        <div className="panel p-3 flex flex-col">
          <div className="overline">Expiry</div>
          <div className="text-sm font-bold mt-1 num">{data?.expiry ?? "—"}</div>
          <Button
            data-testid={OPTION.refreshBtn}
            size="sm"
            variant="outline"
            onClick={() => load(symbol)}
            disabled={loading}
            className="mt-2 h-7 rounded-none text-[11px]"
          >
            <ArrowsClockwise size={12} className={`mr-1 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </Button>
        </div>
      </div>

      {/* Option Chain table */}
      <div className="panel">
        <div className="panel-header">
          <span className="text-[13px] font-semibold">Option Chain · {symbol}</span>
          <span className="overline">OI · Volume · IV · Greeks</span>
        </div>
        <div className="overflow-auto max-h-[640px] scrollbar-thin">
          <table data-testid={OPTION.table} className="w-full text-[11px]">
            <thead className="sticky top-0 bg-card border-b border-border z-10">
              <tr>
                <th colSpan="6" className="px-2 py-1.5 border-r border-border text-center overline text-bullish">CALLS</th>
                <th className="px-2 py-1.5 border-r border-border text-center overline">Strike</th>
                <th colSpan="6" className="px-2 py-1.5 text-center overline text-bearish">PUTS</th>
              </tr>
              <tr className="border-b border-border">
                <th className="px-2 py-1 text-right overline">Δ</th>
                <th className="px-2 py-1 text-right overline">IV</th>
                <th className="px-2 py-1 text-right overline">Vol</th>
                <th className="px-2 py-1 text-right overline">OI Δ</th>
                <th className="px-2 py-1 text-right overline">OI</th>
                <th className="px-2 py-1 text-right overline border-r border-border">LTP</th>
                <th className="px-2 py-1 text-center overline border-r border-border">Strike</th>
                <th className="px-2 py-1 text-left overline">LTP</th>
                <th className="px-2 py-1 text-right overline">OI</th>
                <th className="px-2 py-1 text-right overline">OI Δ</th>
                <th className="px-2 py-1 text-right overline">Vol</th>
                <th className="px-2 py-1 text-right overline">IV</th>
                <th className="px-2 py-1 text-right overline">Δ</th>
              </tr>
            </thead>
            <tbody>
              {data?.chain.map((row) => {
                const ceWidth = (row.ce.oi / maxOI) * 100;
                const peWidth = (row.pe.oi / maxOI) * 100;
                const isITMCE = row.strike < data.spot;
                const isITMPE = row.strike > data.spot;
                return (
                  <tr
                    key={row.strike}
                    className={`border-b border-border/30 hover:bg-secondary/40 ${
                      row.is_atm ? "bg-primary/10" : ""
                    }`}
                  >
                    <td className={`px-2 py-1 text-right num ${isITMCE ? "bg-bullish/5" : ""}`}>{row.ce.delta}</td>
                    <td className={`px-2 py-1 text-right num text-muted-foreground ${isITMCE ? "bg-bullish/5" : ""}`}>{row.ce.iv}</td>
                    <td className={`px-2 py-1 text-right num text-muted-foreground ${isITMCE ? "bg-bullish/5" : ""}`}>{formatCompact(row.ce.volume)}</td>
                    <td className={`px-2 py-1 text-right num ${signClass(row.ce.oi_change)} ${isITMCE ? "bg-bullish/5" : ""}`}>
                      {row.ce.oi_change > 0 ? "+" : ""}{formatCompact(row.ce.oi_change)}
                    </td>
                    <td className={`px-2 py-1 text-right num relative ${isITMCE ? "bg-bullish/5" : ""}`}>
                      <span className="relative z-10">{formatCompact(row.ce.oi)}</span>
                      <span
                        className="absolute top-0 right-0 h-full bg-bullish/15"
                        style={{ width: `${ceWidth}%` }}
                      />
                    </td>
                    <td className={`px-2 py-1 text-right num font-semibold border-r border-border ${isITMCE ? "bg-bullish/5 text-bullish" : ""}`}>
                      {formatNum(row.ce.ltp)}
                    </td>
                    <td className={`px-2 py-1 text-center num font-bold border-r border-border ${
                      row.is_atm ? "text-primary bg-primary/10" : "text-foreground"
                    }`}>
                      {row.strike}
                    </td>
                    <td className={`px-2 py-1 text-left num font-semibold ${isITMPE ? "bg-bearish/5 text-bearish" : ""}`}>
                      {formatNum(row.pe.ltp)}
                    </td>
                    <td className={`px-2 py-1 text-right num relative ${isITMPE ? "bg-bearish/5" : ""}`}>
                      <span className="relative z-10">{formatCompact(row.pe.oi)}</span>
                      <span
                        className="absolute top-0 left-0 h-full bg-bearish/15"
                        style={{ width: `${peWidth}%` }}
                      />
                    </td>
                    <td className={`px-2 py-1 text-right num ${signClass(row.pe.oi_change)} ${isITMPE ? "bg-bearish/5" : ""}`}>
                      {row.pe.oi_change > 0 ? "+" : ""}{formatCompact(row.pe.oi_change)}
                    </td>
                    <td className={`px-2 py-1 text-right num text-muted-foreground ${isITMPE ? "bg-bearish/5" : ""}`}>{formatCompact(row.pe.volume)}</td>
                    <td className={`px-2 py-1 text-right num text-muted-foreground ${isITMPE ? "bg-bearish/5" : ""}`}>{row.pe.iv}</td>
                    <td className={`px-2 py-1 text-right num ${isITMPE ? "bg-bearish/5" : ""}`}>{row.pe.delta}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
