"use client";

import { useRef, useState } from "react";

import type { DataSource } from "@/features/audit-workbench/domain/types";

import { Glyph } from "./Glyph";
import styles from "./UploadDashboardCard.module.css";

type UploadDashboardCardProps = {
  sources: DataSource[];
  onUpload: (dataSourceId: string, file: File) => Promise<void>;
};

export function UploadDashboardCard({
  sources,
  onUpload,
}: UploadDashboardCardProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [selectedSourceId, setSelectedSourceId] = useState("");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isUploading, setIsUploading] = useState(false);

  return (
    <section className={styles.card}>
      <div className={styles.header}>
        <div className={styles.iconWrap}>
          <Glyph name="upload" size={24} />
        </div>
        <div>
          <h2>2. Carga de archivos</h2>
        </div>
      </div>

      <label className={styles.field}>
        <span>Fuente de datos</span>
        <select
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
      </label>

      <p className={styles.supported}>
        Formatos soportados: <strong>CSV, XLSX, Parquet</strong>
      </p>

      <label
        className={styles.dropzone}
        onDragOver={(event) => event.preventDefault()}
        onDrop={(event) => {
          event.preventDefault();
          const droppedFile = event.dataTransfer.files?.[0];
          if (droppedFile) {
            setSelectedFile(droppedFile);
          }
        }}
      >
        <input
          ref={inputRef}
          accept=".csv,.xlsx,.parquet"
          type="file"
          onChange={(event) => setSelectedFile(event.target.files?.[0] ?? null)}
        />
        <div className={styles.dropzoneIcon}>
          <Glyph name="upload" size={30} />
        </div>
        <strong>{selectedFile ? selectedFile.name : "Arrastra y suelta archivos aquí"}</strong>
        <span>{selectedFile ? "Archivo listo para cargar" : "o selecciona un archivo"}</span>
      </label>

      <div className={styles.actions}>
        <button
          className={styles.secondary}
          onClick={() => inputRef.current?.click()}
          type="button"
        >
          Seleccionar archivo
        </button>
        <button
          className={styles.primary}
          disabled={!selectedSourceId || !selectedFile || isUploading}
          onClick={async () => {
            if (!selectedSourceId || !selectedFile) {
              return;
            }
            setIsUploading(true);
            try {
              await onUpload(selectedSourceId, selectedFile);
              setSelectedFile(null);
              setSelectedSourceId("");
              if (inputRef.current) {
                inputRef.current.value = "";
              }
            } finally {
              setIsUploading(false);
            }
          }}
          type="button"
        >
          {isUploading ? "Subiendo..." : "Subir archivo"}
        </button>
      </div>
    </section>
  );
}
