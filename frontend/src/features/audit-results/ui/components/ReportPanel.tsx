"use client";

import { useState } from "react";

import type { AuditReport } from "@/features/audit-wizard/domain/types";
import { apiFileUrl, formatDate } from "@/lib/api";

import styles from "./ReportPanel.module.css";

type ReportPanelProps = {
  reports: AuditReport[];
  /** Ejecución sobre la que se generará el informe; null si no hay una elegida. */
  executionId: string | null;
  pendingClassification: number;
  onGenerate: (title: string, includeDismissed: boolean) => Promise<void>;
};

export function ReportPanel({
  reports,
  executionId,
  pendingClassification,
  onGenerate,
}: ReportPanelProps) {
  const [title, setTitle] = useState("");
  const [includeDismissed, setIncludeDismissed] = useState(false);
  const [isBusy, setIsBusy] = useState(false);

  const handleGenerate = async () => {
    setIsBusy(true);
    try {
      await onGenerate(title.trim(), includeDismissed);
      setTitle("");
    } finally {
      setIsBusy(false);
    }
  };

  return (
    <div className={styles.panel}>
      {executionId === null ? (
        <p className={styles.hint}>
          Selecciona una ejecución específica en los filtros para generar su informe.
        </p>
      ) : (
        <>
          {pendingClassification > 0 ? (
            <p className={styles.warning}>
              Quedan {pendingClassification} excepción(es) sin clasificar. El informe lo dejará
              constar como pendiente de revisión humana.
            </p>
          ) : null}

          <div className={styles.form}>
            <label className={styles.field}>
              <span className={styles.label}>Título del informe</span>
              <input
                className={styles.input}
                onChange={(event) => setTitle(event.target.value)}
                placeholder="Se genera automáticamente si lo dejas vacío"
                value={title}
              />
            </label>

            <label className={styles.checkbox}>
              <input
                checked={includeDismissed}
                onChange={(event) => setIncludeDismissed(event.target.checked)}
                type="checkbox"
              />
              <span>Incluir falsos positivos y no aplica</span>
            </label>

            <button
              className={styles.generate}
              disabled={isBusy}
              onClick={() => void handleGenerate()}
              type="button"
            >
              {isBusy ? "Generando…" : "Generar informe"}
            </button>
          </div>
        </>
      )}

      {reports.length > 0 ? (
        <ul className={styles.list}>
          {reports.map((report) => (
            <li className={styles.item} key={report.id}>
              <div className={styles.itemMain}>
                <span className={styles.itemTitle}>{report.title}</span>
                <span className={styles.itemMeta}>
                  {report.test_code} · generado {formatDate(report.generated_at)} ·{" "}
                  {String(report.summary.findings_reported ?? 0)} excepción(es) reportada(s)
                </span>
              </div>
              <a
                className={styles.download}
                href={apiFileUrl(`/api/reports/${report.id}/download`)}
                rel="noreferrer"
                target="_blank"
              >
                Descargar
              </a>
            </li>
          ))}
        </ul>
      ) : (
        <p className={styles.hint}>Todavía no se ha generado ningún informe en este proyecto.</p>
      )}
    </div>
  );
}
