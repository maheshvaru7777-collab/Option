import { useEffect, useState } from "react";
import api from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  Plugs, PlugsConnected, ArrowSquareOut, CheckCircle, WarningCircle,
  Clipboard, Key, ArrowsClockwise, Trash, Broadcast
} from "@phosphor-icons/react";
import { toast } from "sonner";

const FYERS = {
  statusBtn: "fyers-status-refresh-btn",
  loginUrlBtn: "fyers-login-url-btn",
  tokenInput: "fyers-token-input",
  saveTokenBtn: "fyers-save-token-btn",
  exchangeCodeInput: "fyers-auth-code-input",
  exchangeCodeBtn: "fyers-exchange-code-btn",
  clearTokenBtn: "fyers-clear-token-btn",
};

export default function FyersPage() {
  const [status, setStatus] = useState(null);
  const [loginInfo, setLoginInfo] = useState(null);
  const [token, setToken] = useState("");
  const [authCode, setAuthCode] = useState("");
  const [loadingStatus, setLoadingStatus] = useState(false);
  const [savingToken, setSavingToken] = useState(false);

  const loadStatus = async () => {
    setLoadingStatus(true);
    try {
      const { data } = await api.get("/fyers/status");
      setStatus(data);
    } catch (e) {
      toast.error("Failed to fetch status");
    }
    setLoadingStatus(false);
  };

  useEffect(() => { loadStatus(); }, []);

  const generateLoginUrl = async () => {
    try {
      const { data } = await api.get("/fyers/login-url");
      setLoginInfo(data);
    } catch (e) {
      toast.error(e.response?.data?.detail || "Failed");
    }
  };

  const saveToken = async () => {
    if (!token.trim()) return;
    setSavingToken(true);
    try {
      await api.post("/fyers/set-token", { access_token: token.trim() });
      toast.success("Access token saved");
      setToken("");
      await loadStatus();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Failed to save token");
    }
    setSavingToken(false);
  };

  const exchangeCode = async () => {
    if (!authCode.trim()) return;
    try {
      await api.post("/fyers/exchange-code", { auth_code: authCode.trim() });
      toast.success("Auth code exchanged, token saved");
      setAuthCode("");
      await loadStatus();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Exchange failed");
    }
  };

  const clearToken = async () => {
    if (!window.confirm("Disconnect Fyers? Live data will fall back to simulated.")) return;
    try {
      await api.delete("/fyers/token");
      toast.success("Token cleared");
      await loadStatus();
    } catch (e) {
      toast.error("Failed");
    }
  };

  const copy = (text) => {
    navigator.clipboard.writeText(text);
    toast.success("Copied to clipboard");
  };

  const connected = status?.connected;

  return (
    <div className="space-y-3 max-w-4xl">
      {/* Status banner */}
      <div className={`panel border-l-4 ${connected ? "border-l-bullish" : "border-l-[hsl(var(--ai-accent))]"}`}>
        <div className="p-4 flex items-start gap-3">
          <div className={`w-10 h-10 flex items-center justify-center ${connected ? "bg-bullish/15 text-bullish" : "bg-[hsl(var(--ai-accent))]/15 text-[hsl(var(--ai-accent))]"}`}>
            {connected ? <PlugsConnected size={22} weight="duotone" /> : <Broadcast size={22} weight="duotone" />}
          </div>
          <div className="flex-1">
            <div className="overline mb-1">Fyers Live Data</div>
            <div className="text-base font-semibold">
              {connected ? "Connected — streaming live NSE/BSE data" : "Disconnected — using simulated data"}
            </div>
            <div className="text-[11px] text-muted-foreground mt-1 num">
              APP_ID: {status?.app_id || "—"} · Configured: {status?.configured ? "Yes" : "No"}
              {status?.error && (
                <span className="text-bearish ml-2"> · Error: {status.error}</span>
              )}
            </div>
            {connected && status?.profile && (
              <div className="text-[11px] text-muted-foreground mt-1">
                Logged in as: <span className="num">{status.profile.name || status.profile.fy_id}</span>
              </div>
            )}
          </div>
          <div className="flex gap-2">
            <Button
              data-testid={FYERS.statusBtn}
              size="sm"
              variant="outline"
              onClick={loadStatus}
              disabled={loadingStatus}
              className="rounded-none h-8"
            >
              <ArrowsClockwise size={12} className={`mr-1 ${loadingStatus ? "animate-spin" : ""}`} /> Refresh
            </Button>
            {connected && (
              <Button
                data-testid={FYERS.clearTokenBtn}
                size="sm"
                variant="outline"
                onClick={clearToken}
                className="rounded-none h-8 border-bearish text-bearish hover:bg-bearish/10"
              >
                <Trash size={12} className="mr-1" /> Disconnect
              </Button>
            )}
          </div>
        </div>
      </div>

      {/* How it works */}
      <div className="panel">
        <div className="panel-header">
          <span className="text-[13px] font-semibold">How Fyers Daily Auth Works</span>
        </div>
        <div className="p-4 text-[12px] space-y-2 text-muted-foreground">
          <div>Fyers access tokens are <span className="text-foreground font-semibold">valid for 1 trading day</span>. You must regenerate the token every morning before markets open.</div>
          <ol className="list-decimal pl-5 space-y-1">
            <li>Click <span className="text-foreground font-semibold">Generate Login URL</span> below.</li>
            <li>Open the URL in a new tab and log in to Fyers.</li>
            <li>After login, Fyers redirects you to <span className="num text-foreground">{loginInfo?.redirect_uri || "your configured redirect URI"}</span> with <span className="num text-foreground">?auth_code=XYZ</span> in the URL.</li>
            <li>Copy the auth_code and paste it in the box below — OR if you already have the access_token from your scripts, paste it directly in the second box.</li>
          </ol>
        </div>
      </div>

      {/* Generate login URL */}
      <div className="panel">
        <div className="panel-header">
          <span className="text-[13px] font-semibold flex items-center gap-2">
            <Key size={14} weight="duotone" />
            Step 1 — Generate Fyers Login URL
          </span>
        </div>
        <div className="p-4 space-y-3">
          <Button
            data-testid={FYERS.loginUrlBtn}
            onClick={generateLoginUrl}
            className="rounded-none bg-primary hover:bg-primary/90"
          >
            <Key size={14} className="mr-1" /> Generate Login URL
          </Button>
          {loginInfo && (
            <div className="space-y-2">
              <div className="bg-secondary border border-border p-2 text-[11px] num break-all">
                {loginInfo.auth_url}
              </div>
              <div className="flex gap-2">
                <Button size="sm" variant="outline" onClick={() => copy(loginInfo.auth_url)} className="rounded-none h-7">
                  <Clipboard size={12} className="mr-1" /> Copy URL
                </Button>
                <a href={loginInfo.auth_url} target="_blank" rel="noopener noreferrer">
                  <Button size="sm" className="rounded-none h-7 bg-primary hover:bg-primary/90">
                    <ArrowSquareOut size={12} className="mr-1" /> Open in New Tab
                  </Button>
                </a>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Step 2a — Exchange auth code */}
      <div className="panel">
        <div className="panel-header">
          <span className="text-[13px] font-semibold">Step 2a — Paste Auth Code from Redirect</span>
        </div>
        <div className="p-4 space-y-3">
          <div className="text-[11px] text-muted-foreground">
            After logging in, copy the <span className="num text-foreground">auth_code</span> query parameter from your redirect URL.
          </div>
          <Label className="overline">Auth Code</Label>
          <Input
            data-testid={FYERS.exchangeCodeInput}
            value={authCode}
            onChange={(e) => setAuthCode(e.target.value)}
            placeholder="e.g. eyJ0eXAiOiJKV1QiL..."
            className="bg-secondary border-border rounded-none num"
          />
          <Button
            data-testid={FYERS.exchangeCodeBtn}
            onClick={exchangeCode}
            disabled={!authCode.trim()}
            className="rounded-none bg-primary hover:bg-primary/90"
          >
            <CheckCircle size={14} className="mr-1" /> Exchange & Save Token
          </Button>
        </div>
      </div>

      {/* Step 2b — Direct token paste */}
      <div className="panel">
        <div className="panel-header">
          <span className="text-[13px] font-semibold">Step 2b — Or Paste Access Token Directly</span>
          <span className="overline">Skip Step 1 if you already have it</span>
        </div>
        <div className="p-4 space-y-3">
          <div className="text-[11px] text-muted-foreground">
            If you generate the daily token via your own script (e.g. Fyers TOTP login flow on a server), paste the resulting <span className="num text-foreground">access_token</span> here.
          </div>
          <Label className="overline">Access Token</Label>
          <Textarea
            data-testid={FYERS.tokenInput}
            value={token}
            onChange={(e) => setToken(e.target.value)}
            placeholder="eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9..."
            rows={3}
            className="bg-secondary border-border rounded-none num font-mono text-[11px]"
          />
          <Button
            data-testid={FYERS.saveTokenBtn}
            onClick={saveToken}
            disabled={!token.trim() || savingToken}
            className="rounded-none bg-primary hover:bg-primary/90"
          >
            <CheckCircle size={14} className="mr-1" /> {savingToken ? "Saving…" : "Save Token"}
          </Button>
        </div>
      </div>

      {/* Diagnostic */}
      <div className="panel">
        <div className="panel-header">
          <span className="text-[13px] font-semibold flex items-center gap-2">
            <WarningCircle size={14} weight="duotone" /> Notes & Tips
          </span>
        </div>
        <div className="p-4 text-[12px] text-muted-foreground space-y-1">
          <div>· Live market data automatically falls back to simulated data when Fyers token is missing or rate-limited.</div>
          <div>· Quotes are cached for 2 seconds, option chain for 4 seconds, history for 30 seconds — prevents API limit issues.</div>
          <div>· Token errors trigger a 30-second circuit breaker before retrying Fyers.</div>
          <div>· To change app credentials (APP_ID/SECRET_KEY), edit <span className="num text-foreground">/app/backend/.env</span> and restart backend.</div>
        </div>
      </div>
    </div>
  );
}
