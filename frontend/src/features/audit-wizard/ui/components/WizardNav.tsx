"use client";

import styles from "./WizardNav.module.css";

type WizardNavProps = {
  onBack?: () => void;
  onNext?: () => void;
  backLabel?: string;
  nextLabel: string;
  /** Acción secundaria opcional; vive en la misma fila que la principal. */
  secondaryLabel?: string;
  onSecondary?: () => void;
  /** Motivo por el que no se puede avanzar; también deshabilita el botón. */
  blockedReason?: string | null;
  isBusy?: boolean;
};

/**
 * Única fila de botones de un paso del asistente.
 *
 * Ningún paso debe tener otra fila de acciones: si el usuario ve dos zonas de
 * botones no sabe cuál lo hace avanzar.
 */
export function WizardNav({
  onBack,
  onNext,
  backLabel = "Volver",
  nextLabel,
  secondaryLabel,
  onSecondary,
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
        {secondaryLabel && onSecondary ? (
          <button
            className={styles.secondary}
            disabled={isBusy}
            onClick={onSecondary}
            type="button"
          >
            {secondaryLabel}
          </button>
        ) : null}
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
