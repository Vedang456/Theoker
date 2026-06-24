"use client";

import { useAuth } from "@/lib/auth-context";
import styles from "./dashboard.module.css";

const ACTIONS = [
  { href: "/dashboard/inbox", icon: "📥", title: "Knowledge Inbox", desc: "Upload files or capture quick notes — auto-summarised & tagged" },
  { href: "/dashboard/chat", icon: "💬", title: "Helios Chat", desc: "Ask questions, get answers with sources" },
];

export default function DashboardPage() {
  const { user } = useAuth();

  if (!user) return null;

  return (
    <div className={styles.home}>
      <header className={styles.homeHero}>
        <h2 className={styles.homeTitle}>Welcome back, {user.name}</h2>
        <p className={styles.homeSubtitle}>
          Your personal Context Discovery OS — capture, search, and converse with everything you know.
        </p>
      </header>

      <div className={styles.homeGrid}>
        {ACTIONS.map((a) => (
          <a key={a.href} href={a.href} className={styles.actionCard}>
            <span className={styles.actionIcon}>{a.icon}</span>
            <h3 className={styles.actionTitle}>{a.title}</h3>
            <p className={styles.actionDesc}>{a.desc}</p>
          </a>
        ))}
      </div>
    </div>
  );
}
