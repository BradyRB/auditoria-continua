"use client";

import { useState } from "react";

import styles from "./ParameterEditor.module.css";

type ParameterEntry = {
  key: string;
  value: string;
};

type ParameterEditorProps = {
  entries: ParameterEntry[];
  onChange: (entries: ParameterEntry[]) => void;
};

/**
 * Editor de parámetros clave/valor. Los umbrales los aporta la organización;
 * el sistema nunca inventa un valor por defecto.
 */
export function ParameterEditor({ entries, onChange }: ParameterEditorProps) {
  const [draftKey, setDraftKey] = useState("");
  const [draftValue, setDraftValue] = useState("");

  const handleAdd = () => {
    const key = draftKey.trim();
    if (!key || entries.some((entry) => entry.key === key)) {
      return;
    }
    onChange([...entries, { key, value: draftValue.trim() }]);
    setDraftKey("");
    setDraftValue("");
  };

  return (
    <div className={styles.editor}>
      {entries.length > 0 ? (
        <ul className={styles.list}>
          {entries.map((entry, index) => (
            <li className={styles.item} key={entry.key}>
              <code className={styles.key}>{entry.key}</code>
              <input
                aria-label={`Valor de ${entry.key}`}
                className={styles.input}
                onChange={(event) => {
                  const next = [...entries];
                  next[index] = { ...entry, value: event.target.value };
                  onChange(next);
                }}
                value={entry.value}
              />
              <button
                className={styles.remove}
                onClick={() => onChange(entries.filter((item) => item.key !== entry.key))}
                type="button"
              >
                Quitar
              </button>
            </li>
          ))}
        </ul>
      ) : (
        <p className={styles.empty}>
          Sin parámetros. Agrega los umbrales o políticas que la prueba deba aplicar.
        </p>
      )}

      <div className={styles.addRow}>
        <input
          aria-label="Nombre del parámetro"
          className={styles.input}
          onChange={(event) => setDraftKey(event.target.value)}
          placeholder="dias_tolerancia"
          value={draftKey}
        />
        <input
          aria-label="Valor del parámetro"
          className={styles.input}
          onChange={(event) => setDraftValue(event.target.value)}
          placeholder="0"
          value={draftValue}
        />
        <button
          className={styles.add}
          disabled={!draftKey.trim()}
          onClick={handleAdd}
          type="button"
        >
          Agregar
        </button>
      </div>
    </div>
  );
}
