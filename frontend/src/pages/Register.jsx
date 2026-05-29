import { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { useAuth } from "@/contexts/AuthContext";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { UserCirclePlus } from "@phosphor-icons/react";
import { AUTH } from "@/constants/testIds";

export default function Register() {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const { register } = useAuth();
  const nav = useNavigate();

  const onSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    const res = await register(name, email, password);
    setLoading(false);
    if (!res.ok) setError(res.error);
    else nav("/", { replace: true });
  };

  return (
    <div className="min-h-screen w-full flex items-center justify-center bg-background p-6">
      <form onSubmit={onSubmit} className="w-full max-w-sm space-y-5 border border-border p-6 bg-card">
        <div>
          <div className="overline mb-1">Create Account</div>
          <h2 className="text-2xl font-bold tracking-tight">Join the Terminal</h2>
          <p className="text-xs text-muted-foreground mt-1">
            Trade NSE/BSE with AI-powered tooling.
          </p>
        </div>

        <div className="space-y-1.5">
          <Label className="overline">Full Name</Label>
          <Input
            data-testid={AUTH.nameInput}
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
            minLength={1}
            className="bg-secondary border-border rounded-none h-10 text-sm"
          />
        </div>

        <div className="space-y-1.5">
          <Label className="overline">Email</Label>
          <Input
            data-testid={AUTH.emailInput}
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
            className="bg-secondary border-border rounded-none h-10 text-sm"
          />
        </div>

        <div className="space-y-1.5">
          <Label className="overline">Password (min 6 chars)</Label>
          <Input
            data-testid={AUTH.passwordInput}
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            minLength={6}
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
          <UserCirclePlus size={16} weight="duotone" className="mr-1.5" />
          {loading ? "Creating…" : "Create Account"}
        </Button>

        <div className="text-center text-xs text-muted-foreground">
          Already have an account?{" "}
          <Link to="/login" data-testid={AUTH.toggleBtn} className="text-primary hover:underline">
            Sign in
          </Link>
        </div>
      </form>
    </div>
  );
}
