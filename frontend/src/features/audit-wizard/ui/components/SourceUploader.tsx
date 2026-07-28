"use client";

import { useRef, useState } from "react";

import type { AuditTestDefinition, DataSource, UploadedFile } from "@/features/audit-workbench/domain/types";
import { api, formatBytes } from "@/lib/api";

import { StatusMessage } from "./StatusMessage";
import styles from "./SourceUploader.module.css";

type SourceUploaderProps = {
  projectId: string;
  sources: DataSource[];
  files: UploadedFile[];
  definition: AuditTestDefinition | null;
  onChanged: () => Promise<void>;
  onError: (message: string) => void;
};

export function SourceUploader({
  projectId,
  sources,
  files,
  definition,
  onChanged,
  onError,
}: SourceUploaderProps) {
  const [sourceName, setSourceName] = useState("");
  const [sourceType, setSourceType] = useState("");
  const [selectedSourceId, setSelectedSourceId] = useState("");
  const [isBusy, setIsBusy] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Mantiene una fuente válida seleccionada cuando la lista cambia, ajustando
  // el estado durante el render en lugar de encadenar un efecto.
  const fallbackSourceId = sources.length > 0 ? sources[0].id : "";
  const isSelectionValid = sources.some((item) => item.id === selectedSourceId);
  if (!isSelectionValid && selectedSourceId !== fallbackSourceId) {
    setSelectedSourceId(fallbackSourceId);
  }

  const requiredSources = definition?.required_sources ?? [];
  const registeredTypes = new Set(sources.map((item) => item.source_type));
  const missingSources = requiredSources.filter((item) => !registeredTypes.has(item));

  const handleCreateSource = async () => {
    if (!sourceName.trim() || !sourceType.trim()) {
      return;
    }
    setIsBusy(true);
    try {
      await api.createSource(projectId, {
        name: sourceName.trim(),
        source_type: sourceType.trim(),
        description: null,
      });
      setSourceName("");
      setSourceType("");
      await onChanged();
    } catch (error) {
      onError(error instanceof Error ? error.message : "No se pudo registrar la fuente.");
    } finally {
      setIsBusy(false);
    }
  };

  const handleUpload = async (file: File | undefined) => {
    if (!file || !selectedSourceId) {
      return;
    }
    setIsBusy(true);
    try {
      await api.uploadFile(projectId, selectedSourceId, file);
      await onChanged();
    } catch (error) {
      onError(error instanceof Error ? error.message : "No se pudo cargar el archivo.");
    } finally {
      setIsBusy(false);
      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }
    }
  };

  return (
    <div className={styles.uploader}>
      {requiredSources.length > 0 ? (
        <StatusMessage
          title="Fuentes que exige esta prueba"
          tone={missingSources.length > 0 ? "warning" : "success"}
        >
          {missingSources.length > 0 ? (
            <>
              <p>Faltan por registrar estos tipos de fuente:</p>
              <ul>
                {missingSources.map((item) => (
                  <li key={item}>
                    <code>{item}</code>
                  </li>
                ))}
              </ul>
            </>
          ) : (
            <p>Todas las fuentes requeridas están registradas.</p>
          )}
        </StatusMessage>
      ) : null}

      <div className={styles.sourceForm}>
        <label className={styles.field}>
          <span className={styles.label}>Nombre de la fuente</span>
          <input
            className={styles.input}
            onChange={(event) => setSourceName(event.target.value)}
            placeholder="Exportación de Active Directory"
            value={sourceName}
          />
        </label>

        <label className={styles.field}>
          <span className={styles.label}>Tipo canónico</span>
          <input
            className={styles.input}
            list="wizard-source-types"
            onChange={(event) => setSourceType(event.target.value)}
            placeholder="active_directory"
            value={sourceType}
          />
          <datalist id="wizard-source-types">
            {requiredSources.map((item) => (
              <option key={item} value={item} />
            ))}
          </datalist>
        </label>

        <button
          className={styles.secondaryButton}
          disabled={isBusy || !sourceName.trim() || !sourceType.trim()}
          onClick={() => void handleCreateSource()}
          type="button"
        >
          Registrar fuente
        </button>
      </div>

      <div className={styles.uploadRow}>
        <label className={styles.field}>
          <span className={styles.label}>Cargar archivo en</span>
          <select
            className={styles.input}
            disabled={sources.length === 0}
            onChange={(event) => setSelectedSourceId(event.target.value)}
            value={selectedSourceId}
          >
            {sources.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name} ({item.source_type})
              </option>
            ))}
          </select>
        </label>

        <label className={styles.fileField}>
          <span className={styles.label}>Archivo CSV, XLSX o Parquet</span>
          <input
            accept=".csv,.xlsx,.parquet"
            className={styles.fileInput}
            disabled={isBusy || !selectedSourceId}
            onChange={(event) => void handleUpload(event.target.files?.[0])}
            ref={fileInputRef}
            type="file"
          />
        </label>
      </div>

      {isBusy ? <p className={styles.busy}>Procesando… se está perfilando el archivo.</p> : null}

      {files.length > 0 ? (
        <table className={styles.table}>
          <thead>
            <tr>
              <th>Archivo</th>
              <th>Fuente</th>
              <th>Filas</th>
              <th>Columnas</th>
              <th>Tamaño</th>
              <th>Estado</th>
            </tr>
          </thead>
          <tbody>
            {files.map((file) => (
              <tr key={file.id}>
                <td className={styles.cellName}>{file.original_name}</td>
                <td>{file.data_source?.source_type ?? "—"}</td>
                <td>{file.row_count ?? "—"}</td>
                <td>{file.column_count ?? "—"}</td>
                <td>{formatBytes(file.size_bytes)}</td>
                <td>{file.processing_status}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <p className={styles.empty}>Todavía no hay archivos cargados en este proyecto.</p>
      )}
    </div>
  );
}
