"use client";

import styles from "./StepTabs.module.css";

export type StepTab = {
  id: string;
  label: string;
  /** Estado de la sección, para que el usuario vea qué le falta sin entrar. */
  state?: "pending" | "done" | "blocked";
};

type StepTabsProps = {
  tabs: StepTab[];
  activeId: string;
  onSelect: (id: string) => void;
};

const STATE_SYMBOL: Record<NonNullable<StepTab["state"]>, string> = {
  pending: "•",
  done: "✓",
  blocked: "!",
};

const STATE_CLASS: Record<NonNullable<StepTab["state"]>, string> = {
  pending: styles.markerPending,
  done: styles.markerDone,
  blocked: styles.markerBlocked,
};

export function StepTabs({ tabs, activeId, onSelect }: StepTabsProps) {
  return (
    <div className={styles.tabs} role="tablist">
      {tabs.map((tab) => (
        <button
          aria-selected={tab.id === activeId}
          className={`${styles.tab} ${tab.id === activeId ? styles.tabActive : ""}`}
          key={tab.id}
          onClick={() => onSelect(tab.id)}
          role="tab"
          type="button"
        >
          {tab.state ? (
            <span aria-hidden="true" className={`${styles.marker} ${STATE_CLASS[tab.state]}`}>
              {STATE_SYMBOL[tab.state]}
            </span>
          ) : null}
          <span>{tab.label}</span>
        </button>
      ))}
    </div>
  );
}
