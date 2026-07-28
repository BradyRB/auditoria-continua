"use client";

import { useMemo, useState } from "react";

import type { DataSource } from "@/features/audit-workbench/domain/types";

import styles from "./FileUploadPanel.module.css";

type FileUploadPanelProps = {
  sources: DataSource[];
  onUpload: (dataSourceId: string, file: File) => Promise<void>;
};

export function FileUploadPanel({ sources, onUpload }: FileUploadPanelProps) {
  const [selectedSourceId, setSelectedSourceId] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const canSubmit = useMemo(
    () => Boolean(selectedSourceId) && Boolean(file) && !submitting,
    [file, selectedSourceId, submitting],
  );

  return (
    <section className={styles.panel}>
      <div className={styles.header}>
        <h2 className={styles.title}>Carga de archivos</h2>
        <p className={styles.description}>Soporta CSV, XLSX y Parquet con conservación del original.</p>
      </div>
      <form
        className={styles.form}
        onSubmit={async (event) => {
          event.preventDefault();
          if (!file || !selectedSourceId) {
            return;
          }
          setSubmitting(true);
          try {
            await onUpload(selectedSourceId, file);
            setSelectedSourceId("");
            setFile(null);
          } finally {
            setSubmitting(false);
          }
        }}
      >
        <select
          className={styles.select}
          required
          value={selectedSourceId}
          onChange={(event) => setSelectedSourceId(event.target.value)}
        >
          <option value="">Selecciona una fuente</option>
          {sources.map((source) => (
            <option key={source.id} value={source.id}>
              {source.name} · {source.source_type}
            </option>
          ))}
        </select>
        <label className={styles.fileInput}>
          <span>{file?.name ?? "Seleccionar archivo"}</span>
          <input
            accept=".csv,.xlsx,.parquet"
            type="file"
            onChange={(event) => setFile(event.target.files?.[0] ?? null)}
          />
        </label>
        <button className={styles.button} disabled={!canSubmit} type="submit">
          {submitting ? "Cargando..." : "Cargar archivo"}
        </button>
      </form>
    </section>
  );
}
