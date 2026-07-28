"use client";

import styles from "./WizardNav.module.css";

type WizardNavProps = {
  onBack?: () => void;
  onNext?: () => void;
  backLabel?: string;
  nextLabel: string;
  /** Motivo por el que no se puede avanzar; también deshabilita el botón. */
  blockedReason?: string | null;
  isBusy?: boolean;
};

export function WizardNav({
  onBack,
  onNext,
  backLabel = "Volver",
  nextLabel,
  blockedReason,
  isBusy = false,
}: WizardNavProps) {
  const isBlocked = Boolean(blockedReason) || isBusy || !onNext;

  return (
    <div className={styles.nav}>
      <div className={styles.left}>
        {onBack ? (
          <button className={styles.secondary} onClick={onBack} type="button">
            ← {backLabel}
          </button>
        ) : null}
      </div>

      <div className={styles.right}>
        {blockedReason ? <p className={styles.reason}>{blockedReason}</p> : null}
        <button
          className={styles.primary}
          disabled={isBlocked}
          onClick={onNext}
          title={blockedReason ?? undefined}
          type="button"
        >
          {isBusy ? "Procesando…" : nextLabel}
        </button>
      </div>
    </div>
  );
}
