import { useEffect, useState } from "react";
import api from "@/lib/api";
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";
import { formatINR, formatNum, formatPct, signClass } from "@/lib/format";

export default function Portfolio() {
  const [tab, setTab] = useState("positions");
  const [positions, setPositions] = useState([]);
  const [holdings, setHoldings] = useState([]);
  const [orders, setOrders] = useState([]);
  const [journal, setJournal] = useState([]);

  useEffect(() => {
    let on = true;
    const load = async () => {
      try {
        const [p, h, o, j] = await Promise.all([
          api.get("/portfolio/positions"),
          api.get("/portfolio/holdings"),
          api.get("/portfolio/orders"),
          api.get("/portfolio/journal"),
        ]);
        if (!on) return;
        setPositions(p.data); setHoldings(h.data); setOrders(o.data); setJournal(j.data);
      } catch (_) {}
    };
    load();
    const t = setInterval(load, 6000);
    return () => { on = false; clearInterval(t); };
  }, []);

  const totalInvested = holdings.reduce((s, h) => s + h.invested, 0);
  const totalCurrent = holdings.reduce((s, h) => s + h.current_value, 0);
  const totalPnL = totalCurrent - totalInvested;

  return (
    <div className="space-y-3">
      <div className="panel">
        <div className="panel-header">
          <span className="text-[13px] font-semibold">Portfolio</span>
          <div className="flex gap-4 text-[11px]">
            <div>
              <span className="overline">Invested</span>{" "}
              <span className="num font-bold">{formatINR(totalInvested)}</span>
            </div>
            <div>
              <span className="overline">Current</span>{" "}
              <span className="num font-bold">{formatINR(totalCurrent)}</span>
            </div>
            <div>
              <span className="overline">P&L</span>{" "}
              <span className={`num font-bold ${signClass(totalPnL)}`}>{formatINR(totalPnL)}</span>
            </div>
          </div>
        </div>
        <Tabs value={tab} onValueChange={setTab}>
          <TabsList className="bg-card border-b border-border rounded-none h-auto p-0 w-full justify-start">
            <TabsTrigger value="positions" className="rounded-none h-10 px-4 data-[state=active]:bg-secondary data-[state=active]:border-b-2 data-[state=active]:border-primary">
              Positions ({positions.length})
            </TabsTrigger>
            <TabsTrigger value="holdings" className="rounded-none h-10 px-4 data-[state=active]:bg-secondary data-[state=active]:border-b-2 data-[state=active]:border-primary">
              Holdings ({holdings.length})
            </TabsTrigger>
            <TabsTrigger value="orders" className="rounded-none h-10 px-4 data-[state=active]:bg-secondary data-[state=active]:border-b-2 data-[state=active]:border-primary">
              Orders
            </TabsTrigger>
            <TabsTrigger value="journal" className="rounded-none h-10 px-4 data-[state=active]:bg-secondary data-[state=active]:border-b-2 data-[state=active]:border-primary">
              Trade Journal
            </TabsTrigger>
          </TabsList>

          <TabsContent value="positions" className="m-0">
            <Table
              columns={[
                ["Symbol", (r) => <span className="font-semibold">{r.symbol}</span>],
                ["Side", (r) => <span className={`text-[10px] px-1.5 py-0.5 border ${r.side === "BUY" ? "border-bullish text-bullish" : "border-bearish text-bearish"}`}>{r.side}</span>],
                ["Qty", (r) => r.qty, "right"],
                ["Avg", (r) => formatNum(r.avg_price), "right"],
                ["LTP", (r) => formatNum(r.ltp), "right"],
                ["P&L", (r) => <span className={`font-semibold ${signClass(r.unrealized_pnl)}`}>{formatINR(r.unrealized_pnl)}</span>, "right"],
                ["P&L %", (r) => <span className={signClass(r.unrealized_pct)}>{formatPct(r.unrealized_pct)}</span>, "right"],
              ]}
              rows={positions}
              keyFn={(r) => r.id}
              empty="No open positions."
            />
          </TabsContent>

          <TabsContent value="holdings" className="m-0">
            <Table
              columns={[
                ["Symbol", (r) => <span className="font-semibold">{r.symbol}</span>],
                ["Qty", (r) => r.qty, "right"],
                ["Avg", (r) => formatNum(r.avg_price), "right"],
                ["LTP", (r) => formatNum(r.ltp), "right"],
                ["Invested", (r) => formatINR(r.invested), "right"],
                ["Current", (r) => formatINR(r.current_value), "right"],
                ["P&L", (r) => <span className={`font-semibold ${signClass(r.pnl)}`}>{formatINR(r.pnl)}</span>, "right"],
                ["P&L %", (r) => <span className={signClass(r.pnl_pct)}>{formatPct(r.pnl_pct)}</span>, "right"],
              ]}
              rows={holdings}
              keyFn={(r) => r.symbol}
              empty="No holdings."
            />
          </TabsContent>

          <TabsContent value="orders" className="m-0">
            <Table
              columns={[
                ["Time", (r) => new Date(r.placed_at).toLocaleTimeString()],
                ["Symbol", (r) => <span className="font-semibold">{r.symbol}</span>],
                ["Side", (r) => <span className={r.side === "BUY" ? "text-bullish" : "text-bearish"}>{r.side}</span>],
                ["Type", (r) => r.order_type],
                ["Product", (r) => r.product],
                ["Qty", (r) => r.qty, "right"],
                ["Fill", (r) => formatNum(r.fill_price), "right"],
                ["Status", (r) => <span className="text-bullish">{r.status}</span>],
              ]}
              rows={orders}
              keyFn={(r) => r.id}
              empty="No orders placed yet."
            />
          </TabsContent>

          <TabsContent value="journal" className="m-0">
            <Table
              columns={[
                ["Symbol", (r) => <span className="font-semibold">{r.symbol}</span>],
                ["Side", (r) => r.side],
                ["Qty", (r) => r.qty, "right"],
                ["Entry", (r) => formatNum(r.avg_price), "right"],
                ["Exit", (r) => formatNum(r.exit_price), "right"],
                ["Realized P&L", (r) => <span className={`font-semibold ${signClass(r.realized_pnl)}`}>{formatINR(r.realized_pnl)}</span>, "right"],
                ["Closed", (r) => r.closed_at ? new Date(r.closed_at).toLocaleString() : "—"],
              ]}
              rows={journal}
              keyFn={(r) => r.id}
              empty="No closed trades yet."
            />
          </TabsContent>
        </Tabs>
      </div>
    </div>
  );
}

function Table({ columns, rows, keyFn, empty }) {
  if (!rows.length) {
    return <div className="px-3 py-10 text-center text-[12px] text-muted-foreground">{empty}</div>;
  }
  return (
    <div className="overflow-auto max-h-[640px] scrollbar-thin">
      <table className="w-full text-[12px]">
        <thead className="sticky top-0 bg-card border-b border-border">
          <tr className="text-left">
            {columns.map(([label, _, align]) => (
              <th key={label} className={`overline px-3 py-2 ${align === "right" ? "text-right" : ""}`}>
                {label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={keyFn(r)} className="border-b border-border/40 hover:bg-secondary/40">
              {columns.map(([label, render, align]) => (
                <td key={label} className={`px-3 py-1.5 num ${align === "right" ? "text-right" : ""}`}>
                  {render(r)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
