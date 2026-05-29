import { useState, useEffect, useRef } from "react";
import { Sheet, SheetContent, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Robot, PaperPlaneTilt, CircleNotch, Sparkle } from "@phosphor-icons/react";
import api from "@/lib/api";
import { AI } from "@/constants/testIds";
import { toast } from "sonner";

const QUICK_PROMPTS = [
  "Best option strategy for NIFTY this week?",
  "Should I sell BANKNIFTY straddle today?",
  "Smart money concept setup on RELIANCE?",
  "Explain Max Pain at current NIFTY level",
];

export default function AIAssistantDrawer({ open, onClose }) {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const sessionRef = useRef(null);
  const scrollRef = useRef(null);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages, loading]);

  const send = async (text) => {
    const msg = (text ?? input).trim();
    if (!msg || loading) return;
    setMessages((m) => [...m, { role: "user", text: msg }]);
    setInput("");
    setLoading(true);
    try {
      const { data } = await api.post("/ai/chat", {
        message: msg,
        session_id: sessionRef.current,
        include_market_context: true,
      });
      sessionRef.current = data.session_id;
      setMessages((m) => [...m, { role: "ai", text: data.response }]);
    } catch (e) {
      toast.error("AI request failed");
      setMessages((m) => [...m, { role: "ai", text: "Sorry, I couldn't respond right now." }]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <Sheet open={open} onOpenChange={(v) => !v && onClose()}>
      <SheetContent
        side="right"
        className="w-full sm:w-[420px] p-0 bg-card border-l border-[hsl(var(--ai-accent))]/30 rounded-none flex flex-col"
      >
        <SheetHeader className="px-4 py-3 border-b border-border">
          <SheetTitle className="flex items-center gap-2 text-sm">
            <Robot size={18} weight="duotone" className="text-[hsl(var(--ai-accent))]" />
            <span>AI Trading Assistant</span>
            <span className="ml-auto overline">GPT-5.2</span>
          </SheetTitle>
        </SheetHeader>

        <div ref={scrollRef} className="flex-1 overflow-y-auto scrollbar-thin px-4 py-3 space-y-3">
          {messages.length === 0 && (
            <div className="space-y-3">
              <div className="text-[12px] text-muted-foreground">
                Ask anything about Indian markets, options strategies, technical setups, or smart money concepts.
              </div>
              <div className="space-y-1.5">
                <div className="overline">Quick prompts</div>
                {QUICK_PROMPTS.map((q) => (
                  <button
                    key={q}
                    onClick={() => send(q)}
                    className="block w-full text-left text-[12px] px-2 py-1.5 border border-border hover:border-[hsl(var(--ai-accent))]/50 hover:bg-secondary/50 transition-colors duration-75"
                  >
                    <Sparkle size={12} weight="duotone" className="inline mr-1.5 text-[hsl(var(--ai-accent))]" />
                    {q}
                  </button>
                ))}
              </div>
            </div>
          )}
          {messages.map((m, i) => (
            <div
              key={i}
              className={`text-[13px] leading-relaxed whitespace-pre-wrap ${
                m.role === "user"
                  ? "bg-secondary border border-border px-3 py-2"
                  : "bg-[hsl(var(--ai-accent))]/8 border-l-2 border-[hsl(var(--ai-accent))] pl-3 pr-3 py-2"
              }`}
            >
              {m.role === "ai" && (
                <div className="overline mb-1 text-[hsl(var(--ai-accent))]">AI</div>
              )}
              {m.text}
            </div>
          ))}
          {loading && (
            <div className="flex items-center gap-2 text-[12px] text-muted-foreground">
              <CircleNotch size={14} className="animate-spin" /> Thinking…
            </div>
          )}
        </div>

        <div className="border-t border-border p-3 flex gap-2">
          <Input
            data-testid={AI.input}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && send()}
            placeholder="Ask about NIFTY, options, scanners…"
            className="bg-secondary border-border text-[13px] rounded-none h-9"
          />
          <Button
            data-testid={AI.sendBtn}
            onClick={() => send()}
            disabled={loading || !input.trim()}
            className="bg-[hsl(var(--ai-accent))] hover:bg-[hsl(var(--ai-accent))]/90 text-white rounded-none h-9"
          >
            <PaperPlaneTilt size={14} weight="fill" />
          </Button>
        </div>
      </SheetContent>
    </Sheet>
  );
}
