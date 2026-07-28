"use client";

import { useState } from "react";

import styles from "./ProjectForm.module.css";

type ProjectFormValue = {
  name: string;
  organization: string;
  description: string;
  period_start: string;
  period_end: string;
};

const initialValue: ProjectFormValue = {
  name: "",
  organization: "",
  description: "",
  period_start: "",
  period_end: "",
};

type ProjectFormProps = {
  onSubmit: (value: ProjectFormValue) => Promise<void>;
};

export function ProjectForm({ onSubmit }: ProjectFormProps) {
  const [value, setValue] = useState<ProjectFormValue>(initialValue);
  const [submitting, setSubmitting] = useState(false);

  return (
    <section className={styles.panel}>
      <div className={styles.header}>
        <h2 className={styles.title}>Crear proyecto</h2>
        <p className={styles.description}>Define el contexto base de auditoría y el período.</p>
      </div>
      <form
        className={styles.form}
        onSubmit={async (event) => {
          event.preventDefault();
          setSubmitting(true);
          try {
            await onSubmit(value);
            setValue(initialValue);
          } finally {
            setSubmitting(false);
          }
        }}
      >
        <input
          className={styles.input}
          placeholder="Nombre del proyecto"
          required
          value={value.name}
          onChange={(event) => setValue((current) => ({ ...current, name: event.target.value }))}
        />
        <input
          className={styles.input}
          placeholder="Organización"
          value={value.organization}
          onChange={(event) =>
            setValue((current) => ({ ...current, organization: event.target.value }))
          }
        />
        <textarea
          className={styles.textarea}
          placeholder="Descripción"
          rows={3}
          value={value.description}
          onChange={(event) =>
            setValue((current) => ({ ...current, description: event.target.value }))
          }
        />
        <div className={styles.row}>
          <label className={styles.field}>
            <span>Inicio</span>
            <input
              className={styles.input}
              type="date"
              value={value.period_start}
              onChange={(event) =>
                setValue((current) => ({ ...current, period_start: event.target.value }))
              }
            />
          </label>
          <label className={styles.field}>
            <span>Fin</span>
            <input
              className={styles.input}
              type="date"
              value={value.period_end}
              onChange={(event) =>
                setValue((current) => ({ ...current, period_end: event.target.value }))
              }
            />
          </label>
        </div>
        <button className={styles.button} disabled={submitting} type="submit">
          {submitting ? "Creando..." : "Crear proyecto"}
        </button>
      </form>
    </section>
  );
}
