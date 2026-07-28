"use client";

import { useMemo, useState } from "react";

import type {
  FieldMapping,
  ProjectMappings,
  UploadedFile,
} from "@/features/audit-workbench/domain/types";

import styles from "./MappingEditor.module.css";

type MappingEditorProps = {
  files: UploadedFile[];
  mappings: ProjectMappings | null;
  selectedTestCode: string | null;
  onSave: (mappings: FieldMapping[]) => Promise<void>;
};

type DraftState = Record<
  string,
  {
    uploaded_file_id: string;
    source_column: string;
    transformation: string;
    confirmed: boolean;
  }
>;

export function MappingEditor({
  files,
  mappings,
  selectedTestCode,
  onSave,
}: MappingEditorProps) {
  const [draft, setDraft] = useState<DraftState>({});
  const [saving, setSaving] = useState(false);

  // Ajuste de estado derivado durante el render: el borrador se reconstruye
  // cuando el backend devuelve mapeos nuevos.
  const [syncedMappings, setSyncedMappings] = useState(mappings);
  if (mappings !== syncedMappings) {
    setSyncedMappings(mappings);

    const nextDraft: DraftState = {};
    for (const field of mappings?.required_fields ?? []) {
      const current = mappings?.mappings.find((item) => item.canonical_field === field);
      const proposal = mappings?.proposals.find((item) => item.canonical_field === field);
      nextDraft[field] = {
        uploaded_file_id: current?.uploaded_file_id ?? proposal?.uploaded_file_id ?? "",
        source_column: current?.source_column ?? proposal?.source_column ?? "",
        transformation: current?.transformation ?? "",
        confirmed: current?.confirmed ?? false,
      };
    }
    setDraft(nextDraft);
  }

  const fileOptions = useMemo(
    () =>
      files.map((file) => ({
        id: file.id,
        label: `${file.original_name} · ${file.data_source?.source_type ?? "sin fuente"}`,
        columns: file.column_profiles ?? [],
      })),
    [files],
  );

  return (
    <section className={styles.panel}>
      <div className={styles.header}>
        <div>
          <h2 className={styles.title}>Mapeo canónico</h2>
          <p className={styles.description}>
            {selectedTestCode
              ? `Confirma las columnas requeridas para ${selectedTestCode}.`
              : "Selecciona una prueba para mapear sus campos canónicos."}
          </p>
        </div>
        {mappings ? (
          <span className={`${styles.badge} ${mappings.is_complete ? styles.complete : styles.incomplete}`}>
            {mappings.is_complete ? "Completo" : `Faltan ${mappings.missing_fields.length}`}
          </span>
        ) : null}
      </div>
      {!mappings ? <p className={styles.empty}>No hay mapeos para mostrar todavía.</p> : null}
      {mappings ? (
        <>
          <div className={styles.grid}>
            {mappings.required_fields.map((field) => {
              const selectedFile = fileOptions.find(
                (option) => option.id === draft[field]?.uploaded_file_id,
              );
              return (
                <article key={field} className={styles.row}>
                  <strong>{field}</strong>
                  <select
                    className={styles.select}
                    value={draft[field]?.uploaded_file_id ?? ""}
                    onChange={(event) =>
                      setDraft((current) => ({
                        ...current,
                        [field]: {
                          uploaded_file_id: event.target.value,
                          source_column: "",
                          transformation: current[field]?.transformation ?? "",
                          confirmed: current[field]?.confirmed ?? false,
                        },
                      }))
                    }
                  >
                    <option value="">Seleccionar archivo</option>
                    {fileOptions.map((option) => (
                      <option key={option.id} value={option.id}>
                        {option.label}
                      </option>
                    ))}
                  </select>
                  <select
                    className={styles.select}
                    value={draft[field]?.source_column ?? ""}
                    onChange={(event) =>
                      setDraft((current) => ({
                        ...current,
                        [field]: {
                          ...current[field],
                          source_column: event.target.value,
                        },
                      }))
                    }
                  >
                    <option value="">Seleccionar columna</option>
                    {(selectedFile?.columns ?? []).map((column) => (
                      <option key={column.id} value={column.column_name}>
                        {column.column_name}
                      </option>
                    ))}
                  </select>
                  <input
                    className={styles.input}
                    placeholder="Transformación opcional"
                    value={draft[field]?.transformation ?? ""}
                    onChange={(event) =>
                      setDraft((current) => ({
                        ...current,
                        [field]: {
                          ...current[field],
                          transformation: event.target.value,
                        },
                      }))
                    }
                  />
                  <label className={styles.checkbox}>
                    <input
                      checked={draft[field]?.confirmed ?? false}
                      type="checkbox"
                      onChange={(event) =>
                        setDraft((current) => ({
                          ...current,
                          [field]: {
                            ...current[field],
                            confirmed: event.target.checked,
                          },
                        }))
                      }
                    />
                    Confirmado
                  </label>
                </article>
              );
            })}
          </div>
          <button
            className={styles.button}
            disabled={saving}
            onClick={async () => {
              setSaving(true);
              try {
                const payload = Object.entries(draft)
                  .filter(([, value]) => value.uploaded_file_id && value.source_column)
                  .map(([canonicalField, value]) => ({
                    uploaded_file_id: value.uploaded_file_id,
                    canonical_field: canonicalField,
                    source_column: value.source_column,
                    transformation: value.transformation || null,
                    confirmed: value.confirmed,
                  }));
                await onSave(payload);
              } finally {
                setSaving(false);
              }
            }}
            type="button"
          >
            {saving ? "Guardando..." : "Guardar mapeos"}
          </button>
        </>
      ) : null}
    </section>
  );
}
