import type { AuditTestDefinition } from "@/features/audit-workbench/domain/types";

import { Glyph } from "./Glyph";
import styles from "./TestsOverviewCard.module.css";

type TestsOverviewCardProps = {
  tests: AuditTestDefinition[];
  selectedTestCode: string | null;
  onSelectTest: (testCode: string) => void;
  onOpenCatalog: () => void;
};

export function TestsOverviewCard({
  tests,
  selectedTestCode,
  onSelectTest,
  onOpenCatalog,
}: TestsOverviewCardProps) {
  const visibleTests = tests.filter((test) => test.code.startsWith("C-")).slice(0, 3);

  return (
    <section className={styles.card}>
      <div className={styles.header}>
        <div className={styles.left}>
          <div className={styles.iconWrap}>
            <Glyph name="checklist" size={24} />
          </div>
          <div>
            <h2>3. Catálogo de pruebas</h2>
            <p>Explora y selecciona pruebas del catálogo.</p>
          </div>
        </div>
        <button className={styles.link} onClick={onOpenCatalog} type="button">
          Ver catálogo completo
        </button>
      </div>

      <div className={styles.list}>
        {visibleTests.map((test) => (
          <button
            key={test.id}
            className={`${styles.testCard} ${
              selectedTestCode === test.code ? styles.testCardActive : ""
            }`}
            onClick={() => onSelectTest(test.code)}
            type="button"
          >
            <div>
              <div className={styles.codeRow}>
                <strong>{test.code}</strong>
                <span>{test.code === "C-16" || test.code === "C-30" ? "Implementada" : "Catálogo"}</span>
              </div>
              <p className={styles.name}>{test.name}</p>
              <p className={styles.description}>{test.description}</p>
            </div>
            <span className={styles.book}>⌘</span>
          </button>
        ))}
      </div>

      <button className={styles.action} onClick={onOpenCatalog} type="button">
        Ver todas las pruebas
        <span>›</span>
      </button>
    </section>
  );
}
