import { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { useAuth } from "@/contexts/AuthContext";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ChartLineUp, Lightning } from "@phosphor-icons/react";
import { AUTH } from "@/constants/testIds";

const BG_IMG = "https://static.prod-images.emergentagent.com/jobs/6ec5ae8d-a904-4e43-93f6-71617884a8d9/images/c44ec75e065250bf1d0a818cb055fb4dc1f72e26d421c42a3538fc9741b19639.png";

export default function Login() {
  const [email, setEmail] = useState("admin@algotrade.in");
  const [password, setPassword] = useState("Admin@1234");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const { login } = useAuth();
  const nav = useNavigate();

  const onSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    const res = await login(email, password);
    setLoading(false);
    if (!res.ok) setError(res.error);
    else nav("/", { replace: true });
  };

  return (
    <div className="min-h-screen w-full grid lg:grid-cols-2 bg-background">
      {/* Left — brand panel */}
      <div className="hidden lg:flex relative items-center justify-center p-12 border-r border-border overflow-hidden">
        <div className="absolute inset-0">
          <img src={BG_IMG} alt="" className="w-full h-full object-cover opacity-40" />
          <div className="absolute inset-0 bg-gradient-to-br from-background/95 via-background/70 to-background/95" />
        </div>
        <div className="relative z-10 max-w-md">
          <div className="flex items-center gap-3 mb-8">
            <div className="w-10 h-10 bg-primary/15 border border-primary/40 flex items-center justify-center">
              <ChartLineUp size={22} weight="duotone" className="text-primary" />
            </div>
            <div>
              <div className="text-lg font-bold tracking-tight">ALGOTRADE INDIA</div>
              <div className="overline">Professional Trading Terminal</div>
            </div>
          </div>
          <h1 className="text-3xl font-bold tracking-tight leading-tight mb-3">
            Trade NSE/BSE with institutional-grade tools.
          </h1>
          <p className="text-sm text-muted-foreground leading-relaxed mb-8">
            Live option chain, AI signals, multi-broker connectivity, algo strategies & smart money analytics — built for serious Indian traders.
          </p>
          <div className="grid grid-cols-2 gap-2">
            {[
              ["NIFTY · BANKNIFTY · FINNIFTY", "Real-time chains"],
              ["15+ Brokers", "Unified order flow"],
              ["GPT-5.2", "AI trading copilot"],
              ["Backtesting", "Walk-forward engine"],
            ].map(([t, s]) => (
              <div key={t} className="border border-border px-3 py-2 bg-card/50 backdrop-blur-sm">
                <div className="text-[11px] font-semibold text-foreground">{t}</div>
                <div className="text-[10px] text-muted-foreground">{s}</div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Right — form */}
      <div className="flex items-center justify-center p-6">
        <form onSubmit={onSubmit} className="w-full max-w-sm space-y-5">
          <div>
            <div className="overline mb-1">Sign In</div>
            <h2 className="text-2xl font-bold tracking-tight">Access Terminal</h2>
            <p className="text-xs text-muted-foreground mt-1">
              Enter your credentials to load the trading desk.
            </p>
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="email" className="overline">Email</Label>
            <Input
              id="email"
              data-testid={AUTH.emailInput}
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              className="bg-secondary border-border rounded-none h-10 text-sm"
            />
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="password" className="overline">Password</Label>
            <Input
              id="password"
              data-testid={AUTH.passwordInput}
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              className="bg-secondary border-border rounded-none h-10 text-sm"
            />
          </div>

          {error && (
            <div data-testid={AUTH.errorMsg} className="border border-bearish/40 bg-bearish/10 text-bearish text-xs px-3 py-2">
              {error}
            </div>
          )}

          <Button
            data-testid={AUTH.submitBtn}
            type="submit"
            disabled={loading}
            className="w-full bg-primary hover:bg-primary/90 text-primary-foreground rounded-none h-10 font-semibold"
          >
            <Lightning size={16} weight="fill" className="mr-1.5" />
            {loading ? "Authenticating…" : "Launch Terminal"}
          </Button>

          <div className="text-center text-xs text-muted-foreground">
            New trader?{" "}
            <Link to="/register" data-testid={AUTH.toggleBtn} className="text-primary hover:underline">
              Create account
            </Link>
          </div>

          <div className="text-[10px] text-muted-foreground border-t border-border pt-3">
            Demo credentials prefilled: <span className="num">admin@algotrade.in / Admin@1234</span>
          </div>
        </form>
      </div>
    </div>
  );
}
