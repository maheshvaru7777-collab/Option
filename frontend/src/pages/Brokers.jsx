import { useEffect, useState } from "react";
import api from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger, DialogFooter } from "@/components/ui/dialog";
import { CheckCircle, Plug, PlugsConnected, Trash } from "@phosphor-icons/react";
import { toast } from "sonner";
import { BROKER } from "@/constants/testIds";

export default function Brokers() {
  const [supported, setSupported] = useState([]);
  const [connections, setConnections] = useState([]);
  const [open, setOpen] = useState(false);
  const [selected, setSelected] = useState(null);

  const [apiKey, setApiKey] = useState("");
  const [apiSecret, setApiSecret] = useState("");
  const [clientId, setClientId] = useState("");

  const load = async () => {
    const [s, c] = await Promise.all([
      api.get("/brokers/supported"),
      api.get("/brokers/connections"),
    ]);
    setSupported(s.data);
    setConnections(c.data);
  };

  useEffect(() => { load(); }, []);

  const isConnected = (id) => connections.some((c) => c.broker_id === id);

  const openModal = (broker) => {
    setSelected(broker);
    setApiKey(""); setApiSecret(""); setClientId("");
    setOpen(true);
  };

  const submit = async (e) => {
    e.preventDefault();
    if (!selected) return;
    try {
      await api.post("/brokers/connect", {
        broker_id: selected.id,
        api_key: apiKey,
        api_secret: apiSecret,
        client_id: clientId || null,
      });
      toast.success(`${selected.name} connected`);
      setOpen(false);
      load();
    } catch (e) {
      toast.error("Connection failed");
    }
  };

  const disconnect = async (id) => {
    await api.delete(`/brokers/${id}`);
    toast.success("Disconnected");
    load();
  };

  return (
    <div className="space-y-3">
      <div className="panel">
        <div className="panel-header">
          <span className="text-[13px] font-semibold">Broker Connections</span>
          <span className="overline">{connections.length} active · {supported.length} supported</span>
        </div>
        <div className="p-3 grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-2">
          {supported.map((b) => {
            const connected = isConnected(b.id);
            return (
              <div key={b.id} className={`border p-3 ${connected ? "border-bullish/40 bg-bullish/5" : "border-border bg-card"}`}>
                <div className="flex items-start justify-between">
                  <div className="flex items-center gap-2">
                    <div className={`w-8 h-8 flex items-center justify-center font-bold text-sm ${connected ? "bg-bullish/20 text-bullish" : "bg-secondary text-muted-foreground"}`}>
                      {b.logo}
                    </div>
                    {connected && <PlugsConnected size={14} weight="duotone" className="text-bullish" />}
                  </div>
                </div>
                <div className="text-[12px] font-semibold mt-2">{b.name}</div>
                <div className="text-[10px] text-muted-foreground mt-0.5">
                  {connected ? "Connected" : "Not connected"}
                </div>
                <div className="mt-2 flex gap-1">
                  {!connected ? (
                    <Button
                      data-testid={BROKER.connectBtn(b.id)}
                      size="sm"
                      className="rounded-none h-7 text-[11px] w-full bg-primary hover:bg-primary/90"
                      onClick={() => openModal(b)}
                    >
                      <Plug size={12} className="mr-1" /> Connect
                    </Button>
                  ) : (
                    <Button
                      size="sm"
                      variant="outline"
                      className="rounded-none h-7 text-[11px] w-full border-bearish/40 text-bearish hover:bg-bearish/10"
                      onClick={() => disconnect(b.id)}
                    >
                      <Trash size={12} className="mr-1" /> Disconnect
                    </Button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="bg-card border-border rounded-none max-w-md">
          <DialogHeader>
            <DialogTitle className="text-base font-semibold">Connect {selected?.name}</DialogTitle>
          </DialogHeader>
          <form onSubmit={submit} className="space-y-3">
            <div className="text-[11px] text-muted-foreground bg-secondary border border-border p-2">
              Your API credentials are encrypted at rest. Never share them.
            </div>
            <div className="space-y-1">
              <Label className="overline">API Key</Label>
              <Input
                data-testid={BROKER.apiKeyInput}
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                required minLength={4}
                className="bg-secondary border-border rounded-none num"
              />
            </div>
            <div className="space-y-1">
              <Label className="overline">API Secret</Label>
              <Input
                data-testid={BROKER.apiSecretInput}
                type="password"
                value={apiSecret}
                onChange={(e) => setApiSecret(e.target.value)}
                required minLength={4}
                className="bg-secondary border-border rounded-none num"
              />
            </div>
            <div className="space-y-1">
              <Label className="overline">Client ID (optional)</Label>
              <Input
                value={clientId}
                onChange={(e) => setClientId(e.target.value)}
                className="bg-secondary border-border rounded-none num"
              />
            </div>
            <DialogFooter>
              <Button data-testid={BROKER.saveBtn} type="submit" className="rounded-none w-full bg-primary hover:bg-primary/90">
                <CheckCircle size={14} className="mr-1" /> Connect Broker
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
