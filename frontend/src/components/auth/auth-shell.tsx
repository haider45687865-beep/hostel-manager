import type { ReactNode } from "react";
import Link from "next/link";

export default function AuthShell({ children }: { children: ReactNode }) {
  return (
    <main className="auth-page">
      <section className="auth-showcase" aria-label="Hostel living">
        <Link className="brand-lockup" href="/login" aria-label="Haven sign in">
          <span className="brand-mark" aria-hidden="true">
            <svg viewBox="0 0 32 32" fill="none">
              <path
                d="M5 26V13.5L16 5l11 8.5V26h-8v-8h-6v8H5Z"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinejoin="round"
              />
              <path d="M10 14h3m6 0h3" stroke="currentColor" strokeWidth="2" />
            </svg>
          </span>
          <span>haven<span className="brand-period">.</span></span>
        </Link>

        <div className="showcase-copy">
          <span className="eyebrow eyebrow-light">A better place to belong</span>
          <h1>Room to grow.<br />Space to feel at home.</h1>
          <p>
            One thoughtful place to manage hostel life — for residents, families,
            and the people who make it all work.
          </p>
        </div>

        <div className="showcase-illustration" aria-hidden="true">
          <div className="sun-disc" />
          <div className="illustration-building building-back">
            <div className="window-grid">
              {Array.from({ length: 12 }, (_, index) => (
                <span key={index} />
              ))}
            </div>
          </div>
          <div className="illustration-building building-front">
            <div className="window-grid">
              {Array.from({ length: 15 }, (_, index) => (
                <span key={index} />
              ))}
            </div>
            <span className="building-door" />
          </div>
          <div className="illustration-ground" />
          <div className="illustration-note">
            <span className="note-spark">✳</span>
            <span><strong>Good things</strong><br />happen here.</span>
          </div>
        </div>

        <div className="showcase-footer">
          <span>Made for everyday hostel life</span>
          <span className="showcase-footer-dot" />
          <span>Simple, safe, connected</span>
        </div>
      </section>

      <section className="auth-content">
        <div className="auth-content-inner">{children}</div>
        <footer className="auth-legal">
          <span>© Haven Hostel</span>
          <span>Thoughtfully managed, together.</span>
        </footer>
      </section>
    </main>
  );
}
