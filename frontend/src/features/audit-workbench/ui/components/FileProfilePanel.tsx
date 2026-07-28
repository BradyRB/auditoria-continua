import type { FileProfile } from "@/features/audit-workbench/domain/types";

import styles from "./FileProfilePanel.module.css";

type FileProfilePanelProps = {
  profile: FileProfile | null;
};

export function FileProfilePanel({ profile }: FileProfilePanelProps) {
  return (
    <section className={styles.panel}>
      <div className={styles.header}>
        <h2 className={styles.title}>Perfil del archivo</h2>
        <p className={styles.description}>Nulos, tipos, mínimos, máximos y muestra por columna.</p>
      </div>
      {!profile ? <p className={styles.empty}>Selecciona un archivo para ver su perfil.</p> : null}
      {profile ? (
        <div className={styles.table}>
          {profile.columns.map((column) => (
            <article key={column.id} className={styles.card}>
              <div className={styles.row}>
                <strong>{column.column_name}</strong>
                <span>{column.detected_type}</span>
              </div>
              <p>
                Nulos: {column.null_count} ({column.null_percentage}%)
              </p>
              <p>Distintos: {column.distinct_count}</p>
              <p>Duplicados: {column.duplicate_count}</p>
              <p>Min: {column.minimum_value ?? "n/d"}</p>
              <p>Max: {column.maximum_value ?? "n/d"}</p>
              <p className={styles.sample}>
                Muestra: {column.sample_values.length ? column.sample_values.join(", ") : "sin muestra"}
              </p>
            </article>
          ))}
        </div>
      ) : null}
    </section>
  );
}
