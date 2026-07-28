import type { Finding } from "@/features/audit-workbench/domain/types";
import { CLASSIFICATION_LABELS } from "@/features/audit-results/domain/classification";

import styles from "./ResultsSummary.module.css";

type ResultsSummaryProps = {
  findings: Finding[];
};

export function ResultsSummary({ findings }: ResultsSummaryProps) {
  const pending = findings.filter((item) => item.classification === null).length;
  const confirmed = findings.filter(
    (item) => item.classification === "confirmed_exception",
  ).length;
  const withEvidence = findings.filter((item) => item.evidences.length > 0).length;

  const byClassification = new Map<string, number>();
  for (const finding of findings) {
    const key = finding.classification
      ? CLASSIFICATION_LABELS[finding.classification]
      : "Sin clasificar";
    byClassification.set(key, (byClassification.get(key) ?? 0) + 1);
  }

  return (
    <div className={styles.summary}>
      <div className={styles.tiles}>
        <div className={styles.tile}>
          <span className={styles.tileValue}>{findings.length}</span>
          <span className={styles.tileLabel}>Excepciones</span>
        </div>
        <div className={styles.tile}>
          <span className={styles.tileValue}>{pending}</span>
          <span className={styles.tileLabel}>Sin clasificar</span>
        </div>
        <div className={styles.tile}>
          <span className={styles.tileValue}>{confirmed}</span>
          <span className={styles.tileLabel}>Confirmadas</span>
        </div>
        <div className={styles.tile}>
          <span className={styles.tileValue}>{withEvidence}</span>
          <span className={styles.tileLabel}>Con evidencia</span>
        </div>
      </div>

      {byClassification.size > 0 ? (
        <ul className={styles.breakdown}>
          {[...byClassification.entries()].map(([label, count]) => (
            <li key={label}>
              <span className={styles.breakdownLabel}>{label}</span>
              <span className={styles.breakdownCount}>{count}</span>
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}
