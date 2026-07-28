import type { AuditTestDefinition } from "@/features/audit-workbench/domain/types";

import styles from "./TestCatalogPanel.module.css";

type TestCatalogPanelProps = {
  tests: AuditTestDefinition[];
  selectedTestCode: string | null;
  onSelectTest: (testCode: string) => void;
};

export function TestCatalogPanel({
  tests,
  selectedTestCode,
  onSelectTest,
}: TestCatalogPanelProps) {
  return (
    <section className={styles.panel}>
      <div className={styles.header}>
        <h2 className={styles.title}>Catálogo de pruebas</h2>
        <p className={styles.description}>
          El catálogo completo está registrado; esta fase ejecuta C-16 y C-30.
        </p>
      </div>
      <div className={styles.list}>
        {tests.map((test) => (
          <button
            key={test.id}
            className={`${styles.card} ${selectedTestCode === test.code ? styles.active : ""}`}
            onClick={() => onSelectTest(test.code)}
            type="button"
          >
            <div className={styles.cardHeader}>
              <strong>{test.code}</strong>
              <span className={styles.badge}>
                {test.code === "C-16" || test.code === "C-30" ? "Implementada" : "Catálogo"}
              </span>
            </div>
            <span className={styles.name}>{test.name}</span>
            <p>{test.objective}</p>
          </button>
        ))}
      </div>
    </section>
  );
}
