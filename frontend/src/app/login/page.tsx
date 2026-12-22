import AuthShell from "@/components/auth/auth-shell";
import LoginForm from "@/components/auth/login-form";

export default function LoginPage() {
  return (
    <AuthShell>
      <div className="auth-mobile-brand">
        <span className="brand-mark" aria-hidden="true">h.</span>
        <span>haven<span className="brand-period">.</span></span>
      </div>
      <LoginForm />
    </AuthShell>
  );
}
