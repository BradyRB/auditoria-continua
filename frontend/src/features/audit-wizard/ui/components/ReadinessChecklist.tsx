import type { TestReadiness } from "@/features/audit-wizard/domain/types";

import styles from "./ReadinessChecklist.module.css";

type ReadinessChecklistProps = {
  readiness: TestReadiness | null;
};

export function ReadinessChecklist({ readiness }: ReadinessChecklistProps) {
  if (readiness === null) {
    return <p className={styles.empty}>Selecciona una prueba para verificar su alistamiento.</p>;
  }

  return (
    <ul className={styles.list}>
      {readiness.checks.map((check) => (
        <li
          className={`${styles.item} ${check.passed ? styles.itemPassed : styles.itemFailed}`}
          key={check.key}
        >
          <span aria-hidden="true" className={styles.icon}>
            {check.passed ? "✓" : "!"}
          </span>
          <div className={styles.body}>
            <p className={styles.label}>{check.label}</p>
            <p className={styles.detail}>{check.detail}</p>
          </div>
        </li>
      ))}
    </ul>
  );
}
