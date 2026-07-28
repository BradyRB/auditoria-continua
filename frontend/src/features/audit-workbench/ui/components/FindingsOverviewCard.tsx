import type { Finding } from "@/features/audit-workbench/domain/types";
import { formatDate } from "@/lib/api";

import { Glyph } from "./Glyph";
import styles from "./FindingsOverviewCard.module.css";

type FindingsOverviewCardProps = {
  findings: Finding[];
  onOpenAll: () => void;
};

function getSeverityLabel(severity: string) {
  const normalized = severity.toLowerCase();
  if (normalized === "high" || normalized === "alta") {
    return "Alta";
  }
  if (normalized === "medium" || normalized === "media") {
    return "Media";
  }
  if (normalized === "low" || normalized === "baja") {
    return "Baja";
  }
  if (normalized === "critica") {
    return "Crítica";
  }
  return severity;
}

export function FindingsOverviewCard({
  findings,
  onOpenAll,
}: FindingsOverviewCardProps) {
  const visibleFindings = findings.slice(0, 3);

  return (
    <section className={styles.card}>
      <div className={styles.header}>
        <div className={styles.left}>
          <div className={styles.iconWrap}>
            <Glyph name="bug" size={24} />
          </div>
          <div>
            <h2>4. Hallazgos recientes</h2>
            <p>Revisa los hallazgos más recientes.</p>
          </div>
        </div>
        <button className={styles.link} onClick={onOpenAll} type="button">
          Ver todos
        </button>
      </div>

      <div className={styles.table}>
        <div className={styles.head}>
          <span>Severidad</span>
          <span>Prueba</span>
          <span>Hallazgo</span>
          <span>Estado</span>
          <span>Fecha</span>
        </div>
        {visibleFindings.length === 0 ? (
          <p className={styles.empty}>Aún no hay hallazgos para el proyecto seleccionado.</p>
        ) : null}
        {visibleFindings.map((finding) => (
          <div key={finding.id} className={styles.row}>
            <span className={`${styles.severity} ${styles[finding.severity.toLowerCase()] ?? styles.medium}`}>
              {getSeverityLabel(finding.severity)}
            </span>
            <span>{finding.test_code}</span>
            <span className={styles.findingText}>{finding.title}</span>
            <span className={styles.status}>{finding.review_status}</span>
            <span>{formatDate(finding.created_at)}</span>
          </div>
        ))}
      </div>

      <button className={styles.action} onClick={onOpenAll} type="button">
        Ver todos los hallazgos
        <span>›</span>
      </button>
    </section>
  );
}
