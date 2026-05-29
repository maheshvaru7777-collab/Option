import { useAuth } from "@/contexts/AuthContext";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export default function Settings() {
  const { user } = useAuth();
  return (
    <div className="space-y-3 max-w-2xl">
      <div className="panel">
        <div className="panel-header">
          <span className="text-[13px] font-semibold">Account Settings</span>
        </div>
        <div className="p-4 space-y-3">
          <div className="space-y-1.5">
            <Label className="overline">Name</Label>
            <Input value={user?.name || ""} readOnly className="bg-secondary border-border rounded-none" />
          </div>
          <div className="space-y-1.5">
            <Label className="overline">Email</Label>
            <Input value={user?.email || ""} readOnly className="bg-secondary border-border rounded-none num" />
          </div>
          <div className="space-y-1.5">
            <Label className="overline">Role</Label>
            <Input value={user?.role || ""} readOnly className="bg-secondary border-border rounded-none uppercase" />
          </div>
        </div>
      </div>
      <div className="panel">
        <div className="panel-header">
          <span className="text-[13px] font-semibold">Notifications & Alerts</span>
          <span className="overline">Coming soon</span>
        </div>
        <div className="p-4 text-[12px] text-muted-foreground space-y-1">
          <div>· Desktop notifications</div>
          <div>· Telegram alerts</div>
          <div>· WhatsApp alerts</div>
          <div>· Email alerts</div>
        </div>
      </div>
    </div>
  );
}
