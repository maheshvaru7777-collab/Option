import { useEffect, useState } from "react";
import api from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import { ShieldWarning, FloppyDisk, Warning } from "@phosphor-icons/react";
import { toast } from "sonner";
import { RISK } from "@/constants/testIds";

export default function Risk() {
  const [settings, setSettings] = useState(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => { load(); }, []);

  const load = async () => {
    const { data } = await api.get("/risk/settings");
    setSettings(data);
  };

  const save = async () => {
    setSaving(true);
    try {
      const { data } = await api.post("/risk/settings", settings);
      setSettings(data);
      toast.success("Risk settings saved");
    } catch (e) {
      toast.error("Failed to save");
    }
    setSaving(false);
  };

  const killSwitch = async () => {
    if (!window.confirm("This will DISABLE ALL active strategies immediately. Continue?")) return;
    try {
      await api.post("/risk/kill-switch");
      toast.success("Kill switch activated — all strategies disabled");
      load();
    } catch (e) {
      toast.error("Failed");
    }
  };

  if (!settings) {
    return <div className="text-[12px] text-muted-foreground">Loading…</div>;
  }

  const update = (k, v) => setSettings((s) => ({ ...s, [k]: v }));

  return (
    <div className="space-y-3">
      <div className="panel">
        <div className="panel-header">
          <span className="text-[13px] font-semibold flex items-center gap-2">
            <ShieldWarning size={14} weight="duotone" className="text-warning text-[hsl(var(--ai-accent))]" />
            Risk Management
          </span>
          <span className="overline">Capital protection</span>
        </div>
        <div className="p-4 grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="space-y-1.5">
            <Label className="overline">Daily Loss Limit (₹)</Label>
            <Input
              type="number" min={0}
              value={settings.daily_loss_limit}
              onChange={(e) => update("daily_loss_limit", parseFloat(e.target.value))}
              className="bg-secondary border-border rounded-none num"
            />
            <div className="text-[10px] text-muted-foreground">Trading stops once daily loss exceeds this.</div>
          </div>
          <div className="space-y-1.5">
            <Label className="overline">Max Trades / Day</Label>
            <Input
              type="number" min={1} max={200}
              value={settings.max_trades_per_day}
              onChange={(e) => update("max_trades_per_day", parseInt(e.target.value, 10))}
              className="bg-secondary border-border rounded-none num"
            />
          </div>
          <div className="space-y-1.5">
            <Label className="overline">Max Position Size (₹)</Label>
            <Input
              type="number" min={0}
              value={settings.max_position_size}
              onChange={(e) => update("max_position_size", parseFloat(e.target.value))}
              className="bg-secondary border-border rounded-none num"
            />
          </div>
          <div className="space-y-1.5">
            <Label className="overline">Capital per Trade (%)</Label>
            <Input
              type="number" min={0} max={100} step="0.5"
              value={settings.max_capital_per_trade_pct}
              onChange={(e) => update("max_capital_per_trade_pct", parseFloat(e.target.value))}
              className="bg-secondary border-border rounded-none num"
            />
          </div>
          <div className="space-y-1.5">
            <Label className="overline">Auto Square-off Time (IST)</Label>
            <Input
              type="time"
              value={settings.auto_square_off_time}
              onChange={(e) => update("auto_square_off_time", e.target.value)}
              className="bg-secondary border-border rounded-none num"
            />
          </div>
          <div className="space-y-1.5">
            <Label className="overline">Trade Cooldown (sec)</Label>
            <Input
              type="number" min={0} max={3600}
              value={settings.trade_cooldown_sec}
              onChange={(e) => update("trade_cooldown_sec", parseInt(e.target.value, 10))}
              className="bg-secondary border-border rounded-none num"
            />
          </div>
        </div>
        <div className="border-t border-border p-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <Switch
              checked={settings.kill_switch_enabled}
              onCheckedChange={(v) => update("kill_switch_enabled", v)}
            />
            <Label className="text-[12px]">Kill switch armed</Label>
          </div>
          <div className="flex gap-2">
            <Button
              data-testid={RISK.killSwitch}
              variant="outline"
              onClick={killSwitch}
              className="rounded-none border-bearish text-bearish hover:bg-bearish/10"
            >
              <Warning size={14} weight="fill" className="mr-1" /> Emergency Kill Switch
            </Button>
            <Button
              data-testid={RISK.saveBtn}
              onClick={save}
              disabled={saving}
              className="rounded-none bg-primary hover:bg-primary/90"
            >
              <FloppyDisk size={14} className="mr-1" /> {saving ? "Saving…" : "Save Settings"}
            </Button>
          </div>
        </div>
      </div>

      <div className="panel p-4">
        <div className="text-[12px] font-semibold mb-2">Risk Calculator</div>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-[12px]">
          <div className="border border-border p-2">
            <div className="overline">Suggested Size</div>
            <div className="num text-lg font-bold">
              ₹{(settings.max_position_size * (settings.max_capital_per_trade_pct / 100)).toLocaleString("en-IN")}
            </div>
          </div>
          <div className="border border-border p-2">
            <div className="overline">Risk per Trade</div>
            <div className="num text-lg font-bold text-bearish">
              ₹{(settings.daily_loss_limit / settings.max_trades_per_day).toFixed(0)}
            </div>
          </div>
          <div className="border border-border p-2">
            <div className="overline">Max Daily DD</div>
            <div className="num text-lg font-bold text-bearish">₹{settings.daily_loss_limit.toLocaleString("en-IN")}</div>
          </div>
          <div className="border border-border p-2">
            <div className="overline">Auto Exit</div>
            <div className="num text-lg font-bold">{settings.auto_square_off_time}</div>
          </div>
        </div>
      </div>
    </div>
  );
}
