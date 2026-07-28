import type { AuditProject } from "@/features/audit-workbench/domain/types";

import { Glyph } from "./Glyph";
import styles from "./ProjectSummaryCard.module.css";

type ProjectSummaryCardProps = {
  project: AuditProject | null;
  onOpenDetails: () => void;
};

export function ProjectSummaryCard({
  project,
  onOpenDetails,
}: ProjectSummaryCardProps) {
  return (
    <section className={styles.card}>
      <div className={styles.header}>
        <div className={styles.iconWrap}>
          <Glyph name="document" size={24} />
        </div>
        <div>
          <h2>1. Resumen del proyecto</h2>
        </div>
      </div>

      <div className={styles.formGrid}>
        <label className={styles.field}>
          <span>Proyecto</span>
          <input readOnly value={project?.name ?? ""} />
        </label>
        <label className={styles.field}>
          <span>Organización</span>
          <input readOnly value={project?.organization ?? ""} />
        </label>
        <label className={styles.field}>
          <span>Rango de fechas</span>
          <input
            readOnly
            value={
              project?.period_start && project?.period_end
                ? `${project.period_start}  —  ${project.period_end}`
                : ""
            }
          />
        </label>
      </div>

      <button className={styles.action} onClick={onOpenDetails} type="button">
        Ver detalles del proyecto
        <span>›</span>
      </button>
    </section>
  );
}
