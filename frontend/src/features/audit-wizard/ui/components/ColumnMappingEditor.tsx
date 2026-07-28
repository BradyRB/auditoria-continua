"use client";

import { useMemo, useState } from "react";

import type { ProjectMappings, UploadedFile } from "@/features/audit-workbench/domain/types";
import { api } from "@/lib/api";

import { StatusMessage } from "./StatusMessage";
import styles from "./ColumnMappingEditor.module.css";

type MappingRow = {
  canonical_field: string;
  uploaded_file_id: string;
  source_column: string;
  confirmed: boolean;
  origin: "saved" | "proposed" | "empty";
  reason: string | null;
};

type ColumnMappingEditorProps = {
  projectId: string;
  testCode: string;
  mappings: ProjectMappings | null;
  files: UploadedFile[];
  onSaved: () => Promise<void>;
  onError: (message: string) => void;
};

/** Combina lo ya guardado con las propuestas determinísticas del backend. */
function buildRows(mappings: ProjectMappings | null): MappingRow[] {
  if (mappings === null) {
    return [];
  }

  return mappings.required_fields.map((field) => {
    const saved = mappings.mappings.find((item) => item.canonical_field === field);
    if (saved) {
      return {
        canonical_field: field,
        uploaded_file_id: saved.uploaded_file_id,
        source_column: saved.source_column,
        confirmed: saved.confirmed,
        origin: "saved",
        reason: null,
      };
    }

    const proposal = mappings.proposals.find((item) => item.canonical_field === field);
    if (proposal?.uploaded_file_id && proposal.source_column) {
      return {
        canonical_field: field,
        uploaded_file_id: proposal.uploaded_file_id,
        source_column: proposal.source_column,
        // Una propuesta nunca se da por confirmada: la confirmación es humana.
        confirmed: false,
        origin: "proposed",
        reason: proposal.reason,
      };
    }

    return {
      canonical_field: field,
      uploaded_file_id: "",
      source_column: "",
      confirmed: false,
      origin: "empty",
      reason: proposal?.reason ?? null,
    };
  });
}

export function ColumnMappingEditor({
  projectId,
  testCode,
  mappings,
  files,
  onSaved,
  onError,
}: ColumnMappingEditorProps) {
  const [rows, setRows] = useState<MappingRow[]>(() => buildRows(mappings));
  const [isSaving, setIsSaving] = useState(false);

  // Ajuste de estado derivado durante el render: cuando el backend devuelve
  // mapeos nuevos, la edición local se reconstruye a partir de ellos.
  const [syncedMappings, setSyncedMappings] = useState(mappings);
  if (mappings !== syncedMappings) {
    setSyncedMappings(mappings);
    setRows(buildRows(mappings));
  }

  const columnsByFile = useMemo(() => {
    const result = new Map<string, string[]>();
    for (const file of files) {
      result.set(file.id, (file.column_profiles ?? []).map((item) => item.column_name));
    }
    return result;
  }, [files]);

  const updateRow = (field: string, patch: Partial<MappingRow>) => {
    setRows((current) =>
      current.map((row) => (row.canonical_field === field ? { ...row, ...patch } : row)),
    );
  };

  const confirmedCount = rows.filter(
    (row) => row.confirmed && row.uploaded_file_id && row.source_column,
  ).length;

  const handleAcceptAllProposals = () => {
    setRows((current) =>
      current.map((row) =>
        row.uploaded_file_id && row.source_column ? { ...row, confirmed: true } : row,
      ),
    );
  };

  const handleSave = async () => {
    setIsSaving(true);
    try {
      await api.saveMappings(projectId, {
        test_code: testCode,
        mappings: rows
          .filter((row) => row.uploaded_file_id && row.source_column)
          .map((row) => ({
            uploaded_file_id: row.uploaded_file_id,
            canonical_field: row.canonical_field,
            source_column: row.source_column,
            transformation: null,
            confirmed: row.confirmed,
          })),
      });
      await onSaved();
    } catch (error) {
      onError(error instanceof Error ? error.message : "No se pudo guardar el mapeo.");
    } finally {
      setIsSaving(false);
    }
  };

  if (mappings === null) {
    return <StatusMessage tone="info">Selecciona una prueba para mapear sus campos.</StatusMessage>;
  }

  if (files.length === 0) {
    return (
      <StatusMessage title="No hay archivos para mapear" tone="warning">
        Carga al menos un archivo antes de mapear los campos canónicos.
      </StatusMessage>
    );
  }

  return (
    <div className={styles.editor}>
      <div className={styles.toolbar}>
        <p className={styles.progress}>
          {confirmedCount} de {rows.length} campos canónicos confirmados
        </p>
        <button className={styles.ghostButton} onClick={handleAcceptAllProposals} type="button">
          Confirmar todas las propuestas
        </button>
      </div>

      <ul className={styles.rows}>
        {rows.map((row) => {
          const availableColumns = columnsByFile.get(row.uploaded_file_id) ?? [];
          return (
            <li className={styles.row} key={row.canonical_field}>
              <div className={styles.rowHead}>
                <code className={styles.canonical}>{row.canonical_field}</code>
                {row.origin === "proposed" ? (
                  <span className={styles.tagProposed}>Propuesta automática</span>
                ) : null}
                {row.origin === "empty" ? (
                  <span className={styles.tagMissing}>Sin correspondencia</span>
                ) : null}
              </div>

              <div className={styles.controls}>
                <select
                  aria-label={`Archivo para ${row.canonical_field}`}
                  className={styles.select}
                  onChange={(event) =>
                    updateRow(row.canonical_field, {
                      uploaded_file_id: event.target.value,
                      source_column: "",
                      confirmed: false,
                    })
                  }
                  value={row.uploaded_file_id}
                >
                  <option value="">Elegir archivo…</option>
                  {files.map((file) => (
                    <option key={file.id} value={file.id}>
                      {file.original_name}
                    </option>
                  ))}
                </select>

                <select
                  aria-label={`Columna para ${row.canonical_field}`}
                  className={styles.select}
                  disabled={!row.uploaded_file_id}
                  onChange={(event) =>
                    updateRow(row.canonical_field, {
                      source_column: event.target.value,
                      confirmed: false,
                    })
                  }
                  value={row.source_column}
                >
                  <option value="">Elegir columna…</option>
                  {availableColumns.map((column) => (
                    <option key={column} value={column}>
                      {column}
                    </option>
                  ))}
                </select>

                <label className={styles.confirm}>
                  <input
                    checked={row.confirmed}
                    disabled={!row.uploaded_file_id || !row.source_column}
                    onChange={(event) =>
                      updateRow(row.canonical_field, { confirmed: event.target.checked })
                    }
                    type="checkbox"
                  />
                  <span>Confirmar</span>
                </label>
              </div>

              {row.reason && row.origin !== "saved" ? (
                <p className={styles.reason}>{row.reason}</p>
              ) : null}
            </li>
          );
        })}
      </ul>

      <div className={styles.actions}>
        <button
          className={styles.primaryButton}
          disabled={isSaving}
          onClick={() => void handleSave()}
          type="button"
        >
          {isSaving ? "Guardando…" : "Guardar mapeo"}
        </button>
      </div>
    </div>
  );
}
