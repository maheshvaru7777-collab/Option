import { useState } from "react";
import api from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Sparkle, Lightning, Robot } from "@phosphor-icons/react";
import { toast } from "sonner";
import { AI } from "@/constants/testIds";

const SYMBOLS = ["NIFTY", "BANKNIFTY", "FINNIFTY", "RELIANCE", "TCS", "HDFCBANK"];

export default function AIAssistantPage() {
  const [symbol, setSymbol] = useState("NIFTY");
  const [signal, setSignal] = useState(null);
  const [loading, setLoading] = useState(false);

  const [chatInput, setChatInput] = useState("");
  const [chatLog, setChatLog] = useState([]);
  const [chatLoading, setChatLoading] = useState(false);
  const [sessionId, setSessionId] = useState(null);

  const genSignal = async () => {
    setLoading(true);
    try {
      const { data } = await api.post("/ai/signal", { symbol });
      setSignal(data);
    } catch (e) {
      toast.error("Signal generation failed");
    }
    setLoading(false);
  };

  const sendChat = async () => {
    const msg = chatInput.trim();
    if (!msg || chatLoading) return;
    setChatLog((l) => [...l, { role: "user", text: msg }]);
    setChatInput("");
    setChatLoading(true);
    try {
      const { data } = await api.post("/ai/chat", {
        message: msg,
        session_id: sessionId,
        include_market_context: true,
      });
      setSessionId(data.session_id);
      setChatLog((l) => [...l, { role: "ai", text: data.response }]);
    } catch (e) {
      toast.error("Chat failed");
    }
    setChatLoading(false);
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
      {/* Signal generator */}
      <div className="panel">
        <div className="panel-header">
          <span className="text-[13px] font-semibold flex items-center gap-2">
            <Lightning size={14} weight="duotone" className="text-[hsl(var(--ai-accent))]" />
            AI Trade Signal
          </span>
          <span className="overline">GPT-5.2</span>
        </div>
        <div className="p-4 space-y-3">
          <div className="flex gap-2 items-end">
            <div className="flex-1">
              <Label className="overline">Symbol</Label>
              <Select value={symbol} onValueChange={setSymbol}>
                <SelectTrigger className="bg-secondary border-border rounded-none h-9 mt-1"><SelectValue /></SelectTrigger>
                <SelectContent className="bg-card rounded-none">
                  {SYMBOLS.map((s) => <SelectItem key={s} value={s}>{s}</SelectItem>)}
                </SelectContent>
              </Select>
            </div>
            <Button
              data-testid={AI.signalBtn}
              onClick={genSignal}
              disabled={loading}
              className="rounded-none h-9 bg-[hsl(var(--ai-accent))] hover:bg-[hsl(var(--ai-accent))]/90"
            >
              <Sparkle size={14} weight="duotone" className="mr-1" />
              {loading ? "Generating…" : "Generate Signal"}
            </Button>
          </div>

          {signal && (
            <div className="border border-[hsl(var(--ai-accent))]/30 bg-[hsl(var(--ai-accent))]/5 p-3">
              <div className="overline mb-2 text-[hsl(var(--ai-accent))]">Signal for {signal.symbol}</div>
              <pre className="text-[12px] font-mono whitespace-pre-wrap leading-relaxed">
                {signal.signal_text}
              </pre>
              <div className="text-[10px] text-muted-foreground mt-3 border-t border-border pt-2">
                Generated at: {new Date(signal.generated_at).toLocaleString()} · Not financial advice.
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Chat */}
      <div className="panel flex flex-col" style={{ minHeight: 540 }}>
        <div className="panel-header">
          <span className="text-[13px] font-semibold flex items-center gap-2">
            <Robot size={14} weight="duotone" className="text-[hsl(var(--ai-accent))]" />
            Trading Copilot Chat
          </span>
        </div>
        <div data-testid={AI.history} className="flex-1 overflow-y-auto scrollbar-thin p-3 space-y-3">
          {chatLog.length === 0 && (
            <div className="text-[12px] text-muted-foreground">
              Ask anything about Indian markets — option strategies, smart money, technical setups.
            </div>
          )}
          {chatLog.map((m, i) => (
            <div
              key={i}
              className={`text-[13px] leading-relaxed whitespace-pre-wrap ${
                m.role === "user"
                  ? "bg-secondary border border-border px-3 py-2 ml-auto max-w-[85%]"
                  : "bg-[hsl(var(--ai-accent))]/8 border-l-2 border-[hsl(var(--ai-accent))] pl-3 pr-3 py-2"
              }`}
            >
              {m.text}
            </div>
          ))}
          {chatLoading && (
            <div className="text-[11px] text-muted-foreground">Thinking…</div>
          )}
        </div>
        <div className="border-t border-border p-3 flex gap-2">
          <Input
            data-testid={AI.input}
            value={chatInput}
            onChange={(e) => setChatInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && sendChat()}
            placeholder="Ask about markets, options, strategies…"
            className="bg-secondary border-border rounded-none h-9"
          />
          <Button
            data-testid={AI.sendBtn}
            onClick={sendChat}
            disabled={chatLoading || !chatInput.trim()}
            className="rounded-none h-9 bg-primary hover:bg-primary/90"
          >
            Send
          </Button>
        </div>
      </div>
    </div>
  );
}
