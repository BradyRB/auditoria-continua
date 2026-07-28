"use client";

import { useState } from "react";

import type { DataSource } from "@/features/audit-workbench/domain/types";

import styles from "./SourcePanel.module.css";

type SourcePanelProps = {
  sources: DataSource[];
  suggestedSourceTypes: string[];
  onSubmit: (value: {
    name: string;
    source_type: string;
    description: string;
  }) => Promise<void>;
};

const fallbackSourceTypes = [
  "terminated_employees",
  "active_directory",
  "loan_auxiliary",
  "general_ledger",
];

export function SourcePanel({
  sources,
  suggestedSourceTypes,
  onSubmit,
}: SourcePanelProps) {
  const options = Array.from(new Set([...suggestedSourceTypes, ...fallbackSourceTypes]));
  const [name, setName] = useState("");
  const [sourceType, setSourceType] = useState(options[0] ?? "terminated_employees");
  const [description, setDescription] = useState("");
  const [submitting, setSubmitting] = useState(false);

  return (
    <section className={styles.panel}>
      <div className={styles.header}>
        <h2 className={styles.title}>Fuentes de datos</h2>
        <p className={styles.description}>Registra las fuentes que luego recibirán archivos.</p>
      </div>
      <form
        className={styles.form}
        onSubmit={async (event) => {
          event.preventDefault();
          setSubmitting(true);
          try {
            await onSubmit({ name, source_type: sourceType, description });
            setName("");
            setDescription("");
          } finally {
            setSubmitting(false);
          }
        }}
      >
        <input
          className={styles.input}
          placeholder="Nombre visible"
          required
          value={name}
          onChange={(event) => setName(event.target.value)}
        />
        <select
          className={styles.select}
          value={sourceType}
          onChange={(event) => setSourceType(event.target.value)}
        >
          {options.map((option) => (
            <option key={option} value={option}>
              {option}
            </option>
          ))}
        </select>
        <textarea
          className={styles.textarea}
          rows={2}
          placeholder="Descripción opcional"
          value={description}
          onChange={(event) => setDescription(event.target.value)}
        />
        <button className={styles.button} disabled={submitting} type="submit">
          {submitting ? "Guardando..." : "Registrar fuente"}
        </button>
      </form>
      <div className={styles.list}>
        {sources.length === 0 ? <p className={styles.empty}>Aún no hay fuentes registradas.</p> : null}
        {sources.map((source) => (
          <article key={source.id} className={styles.card}>
            <strong>{source.name}</strong>
            <span>{source.source_type}</span>
            <p>{source.description ?? "Sin descripción"}</p>
          </article>
        ))}
      </div>
    </section>
  );
}
