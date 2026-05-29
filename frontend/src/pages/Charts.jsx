import { useEffect, useRef, useState } from "react";
import { createChart, CandlestickSeries, HistogramSeries } from "lightweight-charts";
import api from "@/lib/api";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { formatNum, formatPct, signClass } from "@/lib/format";
import { CHART, ORDER } from "@/constants/testIds";
import { toast } from "sonner";

const SYMBOLS = ["NIFTY", "BANKNIFTY", "RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK", "SBIN", "TATAMOTORS", "MARUTI", "BHARTIARTL"];
const TIMEFRAMES = ["1m", "5m", "15m", "1h", "1d"];

export default function Charts() {
  const [symbol, setSymbol] = useState("NIFTY");
  const [timeframe, setTimeframe] = useState("5m");
  const [quote, setQuote] = useState(null);
  const [orderQty, setOrderQty] = useState(1);
  const containerRef = useRef(null);
  const chartRef = useRef(null);
  const candleSeriesRef = useRef(null);
  const volSeriesRef = useRef(null);

  // create chart once
  useEffect(() => {
    if (!containerRef.current) return;
    const chart = createChart(containerRef.current, {
      width: containerRef.current.clientWidth,
      height: 460,
      localization: { locale: "en-US", dateFormat: "yyyy-MM-dd" },
      layout: {
        background: { type: "solid", color: "#0F0F13" },
        textColor: "#A1A1AA",
      },
      grid: {
        vertLines: { color: "rgba(255,255,255,0.04)" },
        horzLines: { color: "rgba(255,255,255,0.04)" },
      },
      crosshair: { mode: 1 },
      rightPriceScale: { borderColor: "#27272A" },
      timeScale: { borderColor: "#27272A", timeVisible: true, secondsVisible: false },
    });
    const candle = chart.addSeries(CandlestickSeries, {
      upColor: "#10B981", downColor: "#EF4444",
      borderUpColor: "#10B981", borderDownColor: "#EF4444",
      wickUpColor: "#10B981", wickDownColor: "#EF4444",
    });
    const vol = chart.addSeries(HistogramSeries, {
      color: "#3B82F6",
      priceFormat: { type: "volume" },
      priceScaleId: "",
    });
    vol.priceScale().applyOptions({ scaleMargins: { top: 0.82, bottom: 0 } });

    chartRef.current = chart;
    candleSeriesRef.current = candle;
    volSeriesRef.current = vol;

    const onResize = () => chart.applyOptions({ width: containerRef.current.clientWidth });
    window.addEventListener("resize", onResize);
    return () => { window.removeEventListener("resize", onResize); chart.remove(); };
  }, []);

  // load data
  useEffect(() => {
    let on = true;
    const load = async () => {
      try {
        const [c, q] = await Promise.all([
          api.get(`/market/candles/${symbol}`, { params: { timeframe } }),
          api.get(`/market/quote/${symbol}`),
        ]);
        if (!on) return;
        setQuote(q.data);
        // Dedupe + sort + numeric coerce — Fyers can return partial/duplicate timestamps
        const seen = new Set();
        const rawCandles = (c.data.candles || [])
          .map((x) => ({
            time: Number(x.time),
            open: Number(x.open),
            high: Number(x.high),
            low: Number(x.low),
            close: Number(x.close),
            volume: Number(x.volume || 0),
          }))
          .filter((x) => {
            if (!Number.isFinite(x.time) || seen.has(x.time)) return false;
            seen.add(x.time);
            return true;
          })
          .sort((a, b) => a.time - b.time);
        const candles = rawCandles.map(({ time, open, high, low, close }) => ({
          time, open, high, low, close,
        }));
        const vols = rawCandles.map((x) => ({
          time: x.time,
          value: x.volume,
          color: x.close >= x.open ? "rgba(16, 185, 129, 0.5)" : "rgba(239, 68, 68, 0.5)",
        }));
        candleSeriesRef.current?.setData(candles);
        volSeriesRef.current?.setData(vols);
        chartRef.current?.timeScale().fitContent();
      } catch (_) {}
    };
    load();
    const t = setInterval(load, 6000);
    return () => { on = false; clearInterval(t); };
  }, [symbol, timeframe]);

  const placeOrder = async (side) => {
    try {
      await api.post("/portfolio/order", { symbol, side, qty: orderQty, order_type: "MARKET", product: "MIS" });
      toast.success(`${side} ${orderQty} ${symbol} executed`);
    } catch (e) {
      toast.error("Order failed");
    }
  };

  return (
    <div className="space-y-3">
      {/* Controls */}
      <div className="panel p-3 flex flex-wrap items-center gap-3">
        <div>
          <div className="overline mb-1">Symbol</div>
          <Select value={symbol} onValueChange={setSymbol}>
            <SelectTrigger data-testid={CHART.symbolSelect} className="bg-secondary border-border rounded-none h-9 w-36 text-sm font-bold">
              <SelectValue />
            </SelectTrigger>
            <SelectContent className="bg-card border-border rounded-none">
              {SYMBOLS.map((s) => <SelectItem key={s} value={s}>{s}</SelectItem>)}
            </SelectContent>
          </Select>
        </div>
        <div>
          <div className="overline mb-1">Timeframe</div>
          <div className="flex gap-px bg-border">
            {TIMEFRAMES.map((tf) => (
              <button
                key={tf}
                data-testid={CHART.tfButton(tf)}
                onClick={() => setTimeframe(tf)}
                className={`px-3 h-9 text-[12px] font-mono ${
                  timeframe === tf
                    ? "bg-primary text-primary-foreground"
                    : "bg-secondary text-muted-foreground hover:text-foreground"
                }`}
              >
                {tf}
              </button>
            ))}
          </div>
        </div>
        <div className="flex-1" />
        {quote && (
          <div className="flex items-center gap-4">
            <div>
              <div className="overline">LTP</div>
              <div className="num text-xl font-bold">{formatNum(quote.ltp)}</div>
            </div>
            <div>
              <div className="overline">Change</div>
              <div className={`num text-sm font-semibold ${signClass(quote.change)}`}>
                {quote.change >= 0 ? "+" : ""}{formatNum(quote.change)} ({formatPct(quote.change_pct)})
              </div>
            </div>
            <div className="hidden md:block">
              <div className="overline">High / Low</div>
              <div className="num text-[11px] text-muted-foreground">{formatNum(quote.high)} / {formatNum(quote.low)}</div>
            </div>
          </div>
        )}
      </div>

      {/* Chart + Order entry */}
      <div className="grid grid-cols-1 lg:grid-cols-4 gap-3">
        <div className="panel lg:col-span-3">
          <div className="panel-header">
            <span className="text-[13px] font-semibold">Price Action · {symbol} · {timeframe}</span>
            <span className="overline">Lightweight Charts</span>
          </div>
          <div data-testid={CHART.container} ref={containerRef} className="w-full" />
        </div>

        <div className="panel">
          <div className="panel-header">
            <span className="text-[13px] font-semibold">Quick Order</span>
            <span className="overline">{symbol}</span>
          </div>
          <div className="p-3 space-y-3">
            <div>
              <div className="overline mb-1">Quantity</div>
              <Input
                data-testid={ORDER.qtyInput}
                type="number"
                min={1}
                value={orderQty}
                onChange={(e) => setOrderQty(Math.max(1, parseInt(e.target.value || "1", 10)))}
                className="bg-secondary border-border rounded-none h-9 num"
              />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <Button
                data-testid={ORDER.buyBtn}
                onClick={() => placeOrder("BUY")}
                style={{ backgroundColor: "hsl(158 64% 52%)", color: "#000" }}
                className="rounded-none font-bold hover:opacity-90"
              >
                BUY
              </Button>
              <Button
                data-testid={ORDER.sellBtn}
                onClick={() => placeOrder("SELL")}
                style={{ backgroundColor: "hsl(0 84% 60%)", color: "#fff" }}
                className="rounded-none font-bold hover:opacity-90"
              >
                SELL
              </Button>
            </div>
            <div className="border-t border-border pt-3">
              <div className="overline mb-2">Market Depth</div>
              <div className="grid grid-cols-2 gap-2 text-[11px]">
                {quote && Array.from({ length: 5 }).map((_, i) => {
                  const bidQty = Math.floor(800 - i * 120 + Math.random() * 200);
                  const askQty = Math.floor(700 - i * 100 + Math.random() * 200);
                  return (
                    <div key={i} className="contents">
                      <div className="flex justify-between border border-border/60 px-1.5 py-0.5 num">
                        <span className="text-bullish">{formatNum(quote.bid - i * 0.5)}</span>
                        <span className="text-muted-foreground">{bidQty}</span>
                      </div>
                      <div className="flex justify-between border border-border/60 px-1.5 py-0.5 num">
                        <span className="text-muted-foreground">{askQty}</span>
                        <span className="text-bearish">{formatNum(quote.ask + i * 0.5)}</span>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
