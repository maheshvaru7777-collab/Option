import { useEffect, useState } from "react";
import api from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger, DialogFooter } from "@/components/ui/dialog";
import { Plus, Trash, Play, ChartLine } from "@phosphor-icons/react";
import { toast } from "sonner";
import { STRATEGY } from "@/constants/testIds";
import { formatNum, formatINR, formatPct, signClass } from "@/lib/format";
import { LineChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

const SYMBOLS = ["NIFTY", "BANKNIFTY", "RELIANCE", "TCS", "HDFCBANK", "INFY"];

export default function Strategies() {
  const [strategies, setStrategies] = useState([]);
  const [backtest, setBacktest] = useState(null);
  const [open, setOpen] = useState(false);

  // form state
  const [name, setName] = useState("");
  const [symbol, setSymbol] = useState("NIFTY");
  const [timeframe, setTimeframe] = useState("5m");
  const [side, setSide] = useState("BUY");
  const [target, setTarget] = useState(1.5);
  const [stop, setStop] = useState(0.8);
  const [qty, setQty] = useState(1);

  const load = async () => {
    const { data } = await api.get("/strategies");
    setStrategies(data);
  };

  useEffect(() => { load(); }, []);

  const create = async (e) => {
    e.preventDefault();
    try {
      await api.post("/strategies", {
        name, symbol, timeframe, side,
        target_pct: parseFloat(target),
        stoploss_pct: parseFloat(stop),
        qty: parseInt(qty, 10),
        entry_conditions: [], exit_conditions: [],
      });
      toast.success("Strategy created");
      setName(""); setOpen(false);
      load();
    } catch (e) {
      toast.error("Failed to save strategy");
    }
  };

  const toggle = async (id) => {
    await api.patch(`/strategies/${id}`);
    load();
  };

  const remove = async (id) => {
    await api.delete(`/strategies/${id}`);
    load();
  };

  const runBacktest = async (id) => {
    toast.loading("Running backtest…", { id: "bt" });
    try {
      const { data } = await api.post(`/strategies/${id}/backtest`);
      setBacktest(data);
      toast.success("Backtest complete", { id: "bt" });
    } catch (e) {
      toast.error("Backtest failed", { id: "bt" });
    }
  };

  return (
    <div className="space-y-3">
      <div className="panel">
        <div className="panel-header">
          <span className="text-[13px] font-semibold">Algo Strategies</span>
          <Dialog open={open} onOpenChange={setOpen}>
            <DialogTrigger asChild>
              <Button data-testid={STRATEGY.newBtn} size="sm" className="rounded-none h-7 bg-primary hover:bg-primary/90">
                <Plus size={14} className="mr-1" /> New Strategy
              </Button>
            </DialogTrigger>
            <DialogContent className="bg-card border-border rounded-none max-w-md">
              <DialogHeader>
                <DialogTitle className="text-base font-semibold">Create Strategy</DialogTitle>
              </DialogHeader>
              <form onSubmit={create} className="space-y-3">
                <div className="space-y-1">
                  <Label className="overline">Name</Label>
                  <Input data-testid={STRATEGY.nameInput} value={name} onChange={(e) => setName(e.target.value)} required className="rounded-none bg-secondary" />
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div className="space-y-1">
                    <Label className="overline">Symbol</Label>
                    <Select value={symbol} onValueChange={setSymbol}>
                      <SelectTrigger data-testid={STRATEGY.symbolSelect} className="rounded-none bg-secondary h-9"><SelectValue /></SelectTrigger>
                      <SelectContent className="bg-card rounded-none">
                        {SYMBOLS.map((s) => <SelectItem key={s} value={s}>{s}</SelectItem>)}
                      </SelectContent>
                    </Select>
                  </div>
                  <div className="space-y-1">
                    <Label className="overline">Timeframe</Label>
                    <Select value={timeframe} onValueChange={setTimeframe}>
                      <SelectTrigger className="rounded-none bg-secondary h-9"><SelectValue /></SelectTrigger>
                      <SelectContent className="bg-card rounded-none">
                        {["1m", "5m", "15m", "30m", "1h", "1d"].map((s) => <SelectItem key={s} value={s}>{s}</SelectItem>)}
                      </SelectContent>
                    </Select>
                  </div>
                  <div className="space-y-1">
                    <Label className="overline">Side</Label>
                    <Select value={side} onValueChange={setSide}>
                      <SelectTrigger className="rounded-none bg-secondary h-9"><SelectValue /></SelectTrigger>
                      <SelectContent className="bg-card rounded-none">
                        <SelectItem value="BUY">BUY</SelectItem>
                        <SelectItem value="SELL">SELL</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                  <div className="space-y-1">
                    <Label className="overline">Qty</Label>
                    <Input type="number" min={1} value={qty} onChange={(e) => setQty(e.target.value)} className="rounded-none bg-secondary num" />
                  </div>
                  <div className="space-y-1">
                    <Label className="overline">Target %</Label>
                    <Input type="number" step="0.1" value={target} onChange={(e) => setTarget(e.target.value)} className="rounded-none bg-secondary num" />
                  </div>
                  <div className="space-y-1">
                    <Label className="overline">Stoploss %</Label>
                    <Input type="number" step="0.1" value={stop} onChange={(e) => setStop(e.target.value)} className="rounded-none bg-secondary num" />
                  </div>
                </div>
                <DialogFooter>
                  <Button data-testid={STRATEGY.saveBtn} type="submit" className="rounded-none bg-primary hover:bg-primary/90 w-full">
                    Save Strategy
                  </Button>
                </DialogFooter>
              </form>
            </DialogContent>
          </Dialog>
        </div>

        {strategies.length === 0 ? (
          <div className="px-3 py-10 text-center text-[12px] text-muted-foreground">
            No strategies yet. Create your first algo strategy.
          </div>
        ) : (
          <div className="overflow-auto">
            <table className="w-full text-[12px]">
              <thead className="border-b border-border">
                <tr className="text-left">
                  <th className="overline px-3 py-2">Name</th>
                  <th className="overline px-3 py-2">Symbol</th>
                  <th className="overline px-3 py-2">Side · TF</th>
                  <th className="overline px-3 py-2 text-right">Target/SL</th>
                  <th className="overline px-3 py-2 text-right">Qty</th>
                  <th className="overline px-3 py-2 text-center">Active</th>
                  <th className="overline px-3 py-2 text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {strategies.map((s) => (
                  <tr key={s.id} className="border-b border-border/40 hover:bg-secondary/40">
                    <td className="px-3 py-1.5 font-semibold">{s.name}</td>
                    <td className="px-3 py-1.5">{s.symbol}</td>
                    <td className="px-3 py-1.5">
                      <span className={`text-[10px] px-1.5 py-0.5 border ${s.side === "BUY" ? "border-bullish text-bullish" : "border-bearish text-bearish"}`}>
                        {s.side}
                      </span>
                      <span className="text-[11px] ml-2 text-muted-foreground">{s.timeframe}</span>
                    </td>
                    <td className="px-3 py-1.5 text-right num">
                      <span className="text-bullish">+{s.target_pct}%</span> / <span className="text-bearish">-{s.stoploss_pct}%</span>
                    </td>
                    <td className="px-3 py-1.5 text-right num">{s.qty}</td>
                    <td className="px-3 py-1.5 text-center">
                      <Switch
                        data-testid={STRATEGY.toggleBtn(s.id)}
                        checked={s.is_active}
                        onCheckedChange={() => toggle(s.id)}
                      />
                    </td>
                    <td className="px-3 py-1.5 text-right space-x-1">
                      <Button
                        data-testid={STRATEGY.backtestBtn(s.id)}
                        size="sm"
                        variant="outline"
                        className="rounded-none h-7 text-[11px]"
                        onClick={() => runBacktest(s.id)}
                      >
                        <ChartLine size={12} className="mr-1" /> Backtest
                      </Button>
                      <Button
                        data-testid={STRATEGY.deleteBtn(s.id)}
                        size="sm"
                        variant="ghost"
                        className="rounded-none h-7 text-bearish hover:text-bearish"
                        onClick={() => remove(s.id)}
                      >
                        <Trash size={12} />
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {backtest && (
        <div className="panel">
          <div className="panel-header">
            <span className="text-[13px] font-semibold">Backtest Result</span>
            <span className="overline">{backtest.total_trades} trades</span>
          </div>
          <div className="p-3 grid grid-cols-2 md:grid-cols-6 gap-2 text-[12px]">
            <div className="border border-border p-2">
              <div className="overline">Total P&L</div>
              <div className={`num font-bold text-base ${signClass(backtest.total_pnl)}`}>{formatINR(backtest.total_pnl)}</div>
            </div>
            <div className="border border-border p-2">
              <div className="overline">Win Rate</div>
              <div className="num font-bold text-base">{backtest.win_rate}%</div>
            </div>
            <div className="border border-border p-2">
              <div className="overline">Trades</div>
              <div className="num font-bold text-base">{backtest.total_trades}</div>
            </div>
            <div className="border border-border p-2">
              <div className="overline">Profit Factor</div>
              <div className="num font-bold text-base">{backtest.profit_factor}</div>
            </div>
            <div className="border border-border p-2">
              <div className="overline">Max DD</div>
              <div className="num font-bold text-base text-bearish">-{backtest.max_drawdown_pct}%</div>
            </div>
            <div className="border border-border p-2">
              <div className="overline">Ending Capital</div>
              <div className="num font-bold text-base">{formatINR(backtest.ending_capital)}</div>
            </div>
          </div>
          <div className="px-3 pb-3" style={{ height: 220 }}>
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={backtest.equity_curve}>
                <XAxis dataKey="time" hide />
                <YAxis tick={{ fill: "#A1A1AA", fontSize: 11 }} stroke="#27272A" />
                <Tooltip contentStyle={{ background: "#0F0F13", border: "1px solid #27272A", borderRadius: 0 }} />
                <Line type="monotone" dataKey="value" stroke="#3B82F6" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}
    </div>
  );
}
