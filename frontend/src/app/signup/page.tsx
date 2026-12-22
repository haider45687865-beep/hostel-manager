import Link from "next/link";
import AuthShell from "@/components/auth/auth-shell";

const accountTypes = [
  {
    number: "01",
    title: "Administrator",
    description: "Manage hostel-wide access and settings.",
  },
  {
    number: "02",
    title: "Manager",
    description: "Coordinate residents, rooms, and daily operations.",
  },
  {
    number: "03",
    title: "Student",
    description: "Your room, payments, notices, and requests in one place.",
  },
  {
    number: "04",
    title: "Parent / Guardian",
    description: "Stay connected to the important updates about your student.",
  },
];

export default function SignupPage() {
  return (
    <AuthShell>
      <div className="auth-mobile-brand">
        <span className="brand-mark" aria-hidden="true">h.</span>
        <span>haven<span className="brand-period">.</span></span>
      </div>
      <div className="auth-heading signup-heading">
        <span className="eyebrow">YOUR NEXT CHAPTER</span>
        <h2>Let&apos;s get you settled.</h2>
        <p>Haven has a dedicated space for every part of hostel life.</p>
      </div>
      <div className="signup-role-list">
        {accountTypes.map((account) => (
          <article className="signup-role-card" key={account.number}>
            <span className="signup-role-number">{account.number}</span>
            <span className="signup-role-copy">
              <strong>{account.title}</strong>
              <small>{account.description}</small>
            </span>
            <span className="signup-role-arrow" aria-hidden="true">●</span>
          </article>
        ))}
      </div>
      <div className="signup-notice">
        <span className="notice-lock" aria-hidden="true">⌑</span>
        <p>
          Account registration is managed by your hostel team for now. Contact
          your administrator to get access.
        </p>
      </div>
      <p className="auth-switch">
        Already have an account? <Link href="/login">Sign in</Link>
      </p>
    </AuthShell>
  );
}
