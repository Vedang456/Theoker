"use client";

import { useAuth } from "@/lib/auth-context";
import { useTheme } from "@/lib/theme-context";
import { useRouter, usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import styles from "./dashboard.module.css";

const NAV_ITEMS = [
  { href: "/dashboard", label: "Home", icon: "🏠", match: (p: string) => p === "/dashboard" },
  { href: "/dashboard/inbox", label: "Knowledge Inbox", icon: "📥", match: (p: string) => p.includes("/inbox") },
  { href: "/dashboard/chat", label: "Helios Chat", icon: "💬", match: (p: string) => p.includes("/chat") },
];

function activeAppName(pathname: string): string {
  const item = NAV_ITEMS.find((i) => i.match(pathname));
  return item ? item.label : "Home";
}

function Clock() {
  const [now, setNow] = useState<string>("");

  useEffect(() => {
    const tick = () =>
      setNow(
        new Date().toLocaleString(undefined, {
          weekday: "short",
          hour: "2-digit",
          minute: "2-digit",
        })
      );
    tick();
    const id = setInterval(tick, 1000 * 30);
    return () => clearInterval(id);
  }, []);

  return <span className={styles.clock}>{now}</span>;
}

function TopBar() {
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const pathname = usePathname();

  return (
    <header className={styles.topBar}>
      <div className={styles.topBarLeft}>
        <span className={styles.osLogo}>◆ Theoker</span>
        <span className={styles.activeApp}>{activeAppName(pathname)}</span>
      </div>
      <div className={styles.topBarRight}>
        <Clock />
        <button
          className={styles.iconButton}
          onClick={toggleTheme}
          title={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
          aria-label="Toggle theme"
        >
          {theme === "dark" ? "☀️" : "🌙"}
        </button>
        <div className={styles.topUser}>
          <span className={styles.topUserName}>{user?.name}</span>
          <span className={styles.topUserEmail}>{user?.email}</span>
        </div>
        <button className={styles.iconButton} onClick={logout} title="Sign out" aria-label="Sign out">
          ⏻
        </button>
      </div>
    </header>
  );
}

function Dock() {
  const pathname = usePathname();
  return (
    <aside className={styles.dock}>
      <nav className={styles.dockNav}>
        {NAV_ITEMS.map((item) => (
          <a
            key={item.href}
            href={item.href}
            className={`${styles.navItem} ${item.match(pathname) ? styles.navItemActive : ""}`}
          >
            <span className={styles.navIcon}>{item.icon}</span>
            {item.label}
          </a>
        ))}
      </nav>
    </aside>
  );
}

function DesktopShell({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    if (!loading && !user) {
      router.replace("/login");
    }
  }, [user, loading, router]);

  if (loading || !user) {
    return <div className={styles.loadingScreen}>Loading…</div>;
  }

  return (
    <div className={styles.desktop}>
      <TopBar />
      <div className={styles.windowArea}>
        <div className={styles.window}>
          <div className={styles.titleBar}>
            <div className={styles.trafficLights}>
              <span className={`${styles.light} ${styles.lightClose}`} />
              <span className={`${styles.light} ${styles.lightMin}`} />
              <span className={`${styles.light} ${styles.lightMax}`} />
            </div>
            <span className={styles.windowTitle}>Theoker — {activeAppName(pathname)}</span>
          </div>
          <div className={styles.windowBody}>
            <Dock />
            <main className={styles.mainContent}>{children}</main>
          </div>
        </div>
      </div>
    </div>
  );
}

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  return <DesktopShell>{children}</DesktopShell>;
}
