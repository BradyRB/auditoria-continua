import type { ProjectQualityReport, QualityVerdict } from "@/features/audit-wizard/domain/types";

import styles from "./QualityReportPanel.module.css";

type QualityReportPanelProps = {
  quality: ProjectQualityReport | null;
};

const VERDICT_LABEL: Record<QualityVerdict, string> = {
  passed: "Sin incidencias",
  warning: "Con observaciones",
  blocked: "Bloqueante",
};

const VERDICT_CLASS: Record<QualityVerdict, string> = {
  passed: styles.badgePassed,
  warning: styles.badgeWarning,
  blocked: styles.badgeBlocked,
};

export function QualityReportPanel({ quality }: QualityReportPanelProps) {
  if (quality === null || quality.files.length === 0) {
    return (
      <p className={styles.empty}>
        Carga al menos un archivo para que el sistema evalúe su calidad.
      </p>
    );
  }

  return (
    <div className={styles.panel}>
      <div className={styles.summary}>
        <span className={`${styles.badge} ${VERDICT_CLASS[quality.verdict]}`}>
          {VERDICT_LABEL[quality.verdict]}
        </span>
        <span className={styles.summaryText}>
          {quality.files_total} archivo(s) evaluado(s) · {quality.files_with_blocking_issues} con
          incidencias bloqueantes
        </span>
      </div>

      <ul className={styles.files}>
        {quality.files.map((file) => (
          <li className={styles.file} key={file.uploaded_file_id}>
            <div className={styles.fileHeader}>
              <span className={styles.fileName}>{file.original_name}</span>
              <span className={`${styles.badge} ${VERDICT_CLASS[file.verdict]}`}>
                {VERDICT_LABEL[file.verdict]}
              </span>
            </div>
            <p className={styles.fileMeta}>
              {file.row_count ?? 0} filas · {file.column_count ?? 0} columnas · calidad{" "}
              {file.score.toFixed(0)}/100
            </p>

            {file.issues.length > 0 ? (
              <ul className={styles.issues}>
                {file.issues.map((issue, index) => (
                  <li
                    className={
                      issue.severity === "blocking" ? styles.issueBlocking : styles.issueWarning
                    }
                    key={`${file.uploaded_file_id}-${issue.code}-${issue.column_name ?? index}`}
                  >
                    {issue.column_name ? (
                      <span className={styles.issueColumn}>{issue.column_name}</span>
                    ) : null}
                    <span>{issue.message}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className={styles.clean}>Sin incidencias detectadas en el perfilado.</p>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
