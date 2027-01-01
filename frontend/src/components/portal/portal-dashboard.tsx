"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ApiError, getCurrentUser, PortalUser, signOut } from "@/services/api";
import HostelWorkspace from "@/components/portal/hostel-workspace";

type RoleKey = "super_admin" | "admin" | "manager" | "student" | "parent_guardian";

const roleLabels: Record<RoleKey, string> = {
  super_admin: "Super administrator",
  admin: "Administrator",
  manager: "Manager",
  student: "Student",
  parent_guardian: "Parent / Guardian",
};

const roleNavigation: Record<RoleKey, string[]> = {
  super_admin: ["Overview", "Branches", "Rooms", "Attendance", "Residents", "Bookings", "Payments", "Maintenance", "Notices", "Team & roles"],
  admin: ["Overview", "Branches", "Rooms", "Attendance", "Residents", "Bookings", "Payments", "Maintenance", "Notices", "Team & roles"],
  manager: ["Overview", "Branches", "Rooms", "Attendance", "Residents", "Bookings", "Payments", "Maintenance", "Notices"],
  student: ["Overview", "My room", "Attendance", "Payments", "Maintenance", "Notices"],
  parent_guardian: ["Overview", "My student", "Attendance", "Payments", "Maintenance", "Notices"],
};

const rolePriority: RoleKey[] = ["super_admin", "admin", "manager", "student", "parent_guardian"];

const navigationIcons: Record<string, string> = {
  Overview: "⌂",
  Branches: "⌂",
  Attendance: "◷",
  Residents: "♙",
  Rooms: "▦",
  Bookings: "↗",
  Payments: "◷",
  Maintenance: "✳",
  Notices: "◉",
  "Team & roles": "⚙",
  "My room": "⌂",
  "My student": "♙",
};

const summaryByRole: Record<
  RoleKey,
  { label: string; meta: string; icon: string; tone: string }[]
> = {
  super_admin: [
    { label: "Residents", meta: "Resident records will appear here", icon: "♙", tone: "lavender" },
    { label: "Rooms", meta: "Room inventory is not connected yet", icon: "⌂", tone: "peach" },
    { label: "Bookings", meta: "Booking activity will show here", icon: "↗", tone: "mint" },
    { label: "Open requests", meta: "Maintenance data will show here", icon: "✳", tone: "blue" },
  ],
  admin: [
    { label: "Residents", meta: "Resident records will appear here", icon: "♙", tone: "lavender" },
    { label: "Rooms", meta: "Room inventory is not connected yet", icon: "⌂", tone: "peach" },
    { label: "Bookings", meta: "Booking activity will show here", icon: "↗", tone: "mint" },
    { label: "Open requests", meta: "Maintenance data will show here", icon: "✳", tone: "blue" },
  ],
  manager: [
    { label: "Residents", meta: "Resident records will appear here", icon: "♙", tone: "lavender" },
    { label: "Rooms", meta: "Room inventory is not connected yet", icon: "⌂", tone: "peach" },
    { label: "Bookings", meta: "Booking activity will show here", icon: "↗", tone: "mint" },
    { label: "Open requests", meta: "Maintenance data will show here", icon: "✳", tone: "blue" },
  ],
  student: [
    { label: "My room", meta: "Room details will appear here", icon: "⌂", tone: "lavender" },
    { label: "Payments", meta: "No payment data connected yet", icon: "↗", tone: "peach" },
    { label: "Requests", meta: "Your requests will show here", icon: "✳", tone: "mint" },
    { label: "Notices", meta: "Updates from your hostel team", icon: "◷", tone: "blue" },
  ],
  parent_guardian: [
    { label: "My student", meta: "Student details will appear here", icon: "♙", tone: "lavender" },
    { label: "Payments", meta: "No payment data connected yet", icon: "↗", tone: "peach" },
    { label: "Requests", meta: "Updates will appear here", icon: "✳", tone: "mint" },
    { label: "Notices", meta: "Updates from your hostel team", icon: "◷", tone: "blue" },
  ],
};

function isRoleKey(role: string): role is RoleKey {
  return role in roleLabels;
}

function isWorkspaceSection(
  section: string,
): section is "Attendance" | "Branches" | "Residents" | "Rooms" | "My room" | "My student" {
  return ["Attendance", "Branches", "Residents", "Rooms", "My room", "My student"].includes(section);
}

function formatName(user: PortalUser) {
  return user.nickname?.trim() || user.username;
}

function initials(name: string) {
  return name
    .split(/[\s._-]+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join("");
}

export default function PortalDashboard() {
  const router = useRouter();
  const [user, setUser] = useState<PortalUser | null>(null);
  const [loadError, setLoadError] = useState("");
  const [activeSection, setActiveSection] = useState("Overview");
  const [isSigningOut, setIsSigningOut] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  useEffect(() => {
    let active = true;
    getCurrentUser()
      .then((currentUser) => {
        if (active) setUser(currentUser);
      })
      .catch((reason: unknown) => {
        if (!active) return;
        if (reason instanceof ApiError && reason.status === 401) {
          router.replace("/login");
          return;
        }
        setLoadError(
          reason instanceof Error
            ? reason.message
            : "We couldn't load your account.",
        );
      });

    return () => {
      active = false;
    };
  }, [router]);

  useEffect(() => {
    function resetRestoredSignOut(event: PageTransitionEvent) {
      if (event.persisted) setIsSigningOut(false);
    }

    window.addEventListener("pageshow", resetRestoredSignOut);
    return () => window.removeEventListener("pageshow", resetRestoredSignOut);
  }, []);

  const activeRole = useMemo(() => {
    const assigned = new Set((user?.roles ?? []).filter(isRoleKey));
    return rolePriority.find((role) => assigned.has(role));
  }, [user?.roles]);

  const navigation = activeRole ? roleNavigation[activeRole] : [];
  const summaries = activeRole ? summaryByRole[activeRole] : [];
  const displayName = user ? formatName(user) : "";

  async function handleSignOut() {
    setIsSigningOut(true);
    try {
      await signOut();
      router.replace("/login");
      router.refresh();
    } catch (reason) {
      setLoadError(
        reason instanceof Error
          ? reason.message
          : "We couldn't sign you out. Please try again.",
      );
      setIsSigningOut(false);
    }
  }

  if (loadError && !user) {
    return (
      <main className="portal-message-page">
        <div className="portal-message-card">
          <span className="eyebrow">PORTAL CONNECTION</span>
          <h1>We couldn&apos;t reach your account.</h1>
          <p>{loadError}</p>
          <Link className="button-primary button-link" href="/login">Return to sign in</Link>
        </div>
      </main>
    );
  }

  if (!user) {
    return (
      <main className="portal-loading">
        <span className="loading-mark" aria-hidden="true">h.</span>
        <p>Opening your space…</p>
      </main>
    );
  }

  if (!activeRole) {
    return (
      <main className="portal-message-page">
        <div className="portal-message-card">
          <span className="eyebrow">ACCOUNT READY</span>
          <h1>Your portal access is being set up.</h1>
          <p>
            This account does not have a hostel role yet. Ask your hostel
            administrator to assign your access.
          </p>
          <button
            className="button-secondary"
            type="button"
            onClick={handleSignOut}
            disabled={isSigningOut}
          >
            {isSigningOut ? "Signing out…" : "Sign out"}
          </button>
        </div>
      </main>
    );
  }

  const sectionDescription =
    activeSection === "Overview"
      ? "Your hostel at a glance."
      : `${activeSection} workspace`;

  return (
    <main className="portal-layout">
      <aside className={`portal-sidebar${mobileMenuOpen ? " is-open" : ""}`}>
        <Link className="portal-brand" href="/portal">
          <span className="brand-mark" aria-hidden="true">
            <svg viewBox="0 0 32 32" fill="none">
              <path d="M5 26V13.5L16 5l11 8.5V26h-8v-8h-6v8H5Z" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" />
              <path d="M10 14h3m6 0h3" stroke="currentColor" strokeWidth="2" />
            </svg>
          </span>
          <span>haven<span className="brand-period">.</span></span>
        </Link>

        <div className="portal-workspace">
          <span className="workspace-avatar">H</span>
          <span className="workspace-copy">
            <strong>Hostel portal</strong>
            <small>{roleLabels[activeRole]} portal</small>
          </span>
          <span className="workspace-chevron" aria-hidden="true">⌄</span>
        </div>

        <span className="nav-caption">WORKSPACE</span>
        <nav className="portal-nav" aria-label="Portal sections">
          {navigation.map((item) => (
            <button
              className={`portal-nav-item${activeSection === item ? " is-active" : ""}`}
              key={item}
              type="button"
              onClick={() => {
                setActiveSection(item);
                setMobileMenuOpen(false);
              }}
            >
              <span className="nav-icon" aria-hidden="true">
                {navigationIcons[item] ?? "·"}
              </span>
              <span>{item}</span>
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="help-card">
            <span className="help-spark" aria-hidden="true">✦</span>
            <strong>Need a hand?</strong>
            <p>Your hostel team is here to help.</p>
            <button type="button" onClick={() => setActiveSection("Help & support")}>Get support <span aria-hidden="true">→</span></button>
          </div>
          <button
            className="portal-nav-item signout-nav"
            type="button"
            onClick={handleSignOut}
            disabled={isSigningOut}
          >
            <span className="nav-icon" aria-hidden="true">↪</span>
            <span>{isSigningOut ? "Signing out…" : "Sign out"}</span>
          </button>
        </div>
      </aside>

      {mobileMenuOpen && (
        <button
          className="sidebar-scrim"
          aria-label="Close menu"
          type="button"
          onClick={() => setMobileMenuOpen(false)}
        />
      )}

      <section className="portal-main">
        <header className="portal-topbar">
          <button
            className="mobile-menu-toggle"
            type="button"
            aria-label="Open menu"
            onClick={() => setMobileMenuOpen(true)}
          >
            <span /><span /><span />
          </button>
          <div className="breadcrumb"><span>Hostel portal</span><span>/</span><strong>{activeSection}</strong></div>
          <div className="topbar-actions">
            <button
              className="icon-button notification-button"
              type="button"
              aria-label="Open notices"
              onClick={() => setActiveSection("Notices")}
            >
              <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
                <path d="M18 9a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9ZM10 21h4" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
              <span />
            </button>
            <span className="topbar-divider" />
            <div className="user-menu">
              <span className="user-avatar">{initials(displayName)}</span>
              <span className="user-menu-copy"><strong>{displayName}</strong><small>{roleLabels[activeRole]}</small></span>
              <span className="workspace-chevron" aria-hidden="true">⌄</span>
            </div>
          </div>
        </header>

        <div className="portal-content">
          {loadError && <p className="inline-error" role="alert">{loadError}</p>}
          <div className="page-title-row">
            <div>
              <span className="eyebrow">YOUR HOSTEL AT A GLANCE</span>
              <h1>{activeSection === "Overview" ? `Good to see you, ${displayName}.` : activeSection}</h1>
              <p>{sectionDescription}</p>
            </div>
            <span className="portal-role-pill">{roleLabels[activeRole]}</span>
          </div>

          {isWorkspaceSection(activeSection) ? (
            <HostelWorkspace section={activeSection} role={activeRole} />
          ) : (
            <>
          <div className="portal-welcome-banner">
            <div className="welcome-copy">
              <span className="welcome-pill"><span /> YOUR {roleLabels[activeRole].toUpperCase()} SPACE</span>
              <h2>A little more at home.</h2>
              <p>Your hostel updates and everyday essentials, all together.</p>
              <button
                className="welcome-link"
                type="button"
                onClick={() => setActiveSection(navigation[1] ?? "Overview")}
              >
                Explore your portal <span aria-hidden="true">→</span>
              </button>
            </div>
            <div className="welcome-art" aria-hidden="true">
              <div className="welcome-art-sun" />
              <div className="welcome-art-house">
                <span /><span /><span /><span /><span /><span /><span /><span />
              </div>
              <div className="welcome-art-plant"><i /><i /><i /><b /></div>
              <div className="welcome-art-ground" />
              <span className="welcome-art-star">✳</span>
            </div>
          </div>

          <div className="summary-grid">
            {summaries.map((item) => (
              <article className="summary-card" key={item.label}>
                <div className="summary-card-top">
                  <span>{item.label}</span>
                  <span className={`summary-icon ${item.tone}`} aria-hidden="true">{item.icon}</span>
                </div>
                <strong className="summary-value">—</strong>
                <span className="summary-meta">{item.meta}</span>
              </article>
            ))}
          </div>

          <div className="portal-lower-grid">
            <section className="panel-card activity-panel">
              <div className="panel-heading">
                <div><h2>{activeSection === "Overview" ? "Coming up" : activeSection}</h2><p>A calm place to keep track of the little things.</p></div>
                <button className="text-button" type="button" onClick={() => setActiveSection("Notices")}>View notices <span aria-hidden="true">→</span></button>
              </div>
              <div className="empty-state">
                <span className="empty-state-icon" aria-hidden="true">✳</span>
                <strong>You&apos;re all caught up</strong>
                <p>New updates from your hostel will show up here.</p>
              </div>
            </section>
            <section className="panel-card help-panel">
              <span className="help-panel-art" aria-hidden="true">✦</span>
              <span className="eyebrow">HERE FOR YOU</span>
              <h2>Need something?</h2>
              <p>From a quick question to a room request, your hostel team is just a message away.</p>
              <button className="button-dark" type="button" onClick={() => setActiveSection("Maintenance")}>
                Visit help desk <span aria-hidden="true">→</span>
              </button>
            </section>
          </div>
            </>
          )}
          <footer className="portal-footer">
            <span>Made for the place you call home.</span>
            <span>Hostel portal <i /> {roleLabels[activeRole]}</span>
          </footer>
        </div>
      </section>
    </main>
  );
}
