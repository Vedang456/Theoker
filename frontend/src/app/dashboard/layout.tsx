"use client";

import { useAuth } from "@/lib/auth-context";
import Link from "next/link";
import { useTheme } from "@/lib/theme-context";
import { useRouter, usePathname } from "next/navigation";
import { useEffect } from "react";
import Capture from "./capture/Capture";
import styles from "./dashboard.module.css";

const NAV_ITEMS = [
  { href: "/dashboard/flow", label: "Flow", hint: "See what each part is doing" },
  { href: "/dashboard/files", label: "Files", hint: "Choose folders, build the index" },
  { href: "/dashboard/inbox", label: "Knowledge", hint: "What is stored, by topic" },
  { href: "/dashboard/chat", label: "Ask", hint: "Questions and answers" },
  { href: "/dashboard/vectors", label: "Vector map", hint: "Search and see what is stored" },
];

function TopBar() {
  const { user, logout, authEnabled } = useAuth();
  const { theme, toggleTheme } = useTheme();

  return (
    <header className={styles.topBar}>
      <div className={styles.topBarLeft}>
        <span className={styles.osLogo}>◆ Theoker</span>
      </div>
      <div className={styles.topBarRight}>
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
        {authEnabled && (
          <button className={styles.iconButton} onClick={logout} title="Sign out" aria-label="Sign out">
            ⏻
          </button>
        )}
      </div>
    </header>
  );
}

function Sidebar() {
  const pathname = usePathname();
  return (
    <aside className={styles.sidebar}>
      <Capture />
      <nav className={styles.nav}>
        {NAV_ITEMS.map((item) => (
          <Link
            key={item.href}
            href={item.href}
            className={`${styles.navItem} ${pathname.startsWith(item.href) ? styles.navItemActive : ""}`}
          >
            <span>{item.label}</span>
            <span className={styles.navHint}>{item.hint}</span>
          </Link>
        ))}
      </nav>
    </aside>
  );
}

function Shell({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!loading && !user) {
      router.replace("/login");
    }
  }, [user, loading, router]);

  if (loading || !user) {
    return <div className={styles.loadingScreen}>Loading…</div>;
  }

  return (
    <div className={styles.shell}>
      <TopBar />
      <div className={styles.body}>
        <Sidebar />
        <main className={styles.mainContent}>{children}</main>
      </div>
    </div>
  );
}

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  return <Shell>{children}</Shell>;
}
