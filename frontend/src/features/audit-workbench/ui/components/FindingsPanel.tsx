"use client";

import { useMemo, useState } from "react";

import type { Finding } from "@/features/audit-workbench/domain/types";

import styles from "./FindingsPanel.module.css";

type FindingsPanelProps = {
  findings: Finding[];
};

export function FindingsPanel({ findings }: FindingsPanelProps) {
  const [severityFilter, setSeverityFilter] = useState("all");
  const [testFilter, setTestFilter] = useState("all");

  const testOptions = useMemo(
    () => Array.from(new Set(findings.map((finding) => finding.test_code))),
    [findings],
  );

  const filtered = useMemo(
    () =>
      findings.filter((finding) => {
        const severityOk = severityFilter === "all" || finding.severity === severityFilter;
        const testOk = testFilter === "all" || finding.test_code === testFilter;
        return severityOk && testOk;
      }),
    [findings, severityFilter, testFilter],
  );

  return (
    <section className={styles.panel}>
      <div className={styles.header}>
        <div>
          <h2 className={styles.title}>Hallazgos</h2>
          <p className={styles.description}>
            Cada excepción conserva trazabilidad y evidencia estructurada.
          </p>
        </div>
        <div className={styles.filters}>
          <select
            className={styles.select}
            value={severityFilter}
            onChange={(event) => setSeverityFilter(event.target.value)}
          >
            <option value="all">Todas las severidades</option>
            <option value="high">Alta técnica</option>
            <option value="medium">Media técnica</option>
            <option value="low">Baja técnica</option>
            <option value="critica">Crítica</option>
            <option value="alta">Alta catálogo</option>
            <option value="media">Media catálogo</option>
          </select>
          <select
            className={styles.select}
            value={testFilter}
            onChange={(event) => setTestFilter(event.target.value)}
          >
            <option value="all">Todas las pruebas</option>
            {testOptions.map((option) => (
              <option key={option} value={option}>
                {option}
              </option>
            ))}
          </select>
        </div>
      </div>
      {filtered.length === 0 ? (
        <p className={styles.empty}>No hay hallazgos para los filtros actuales.</p>
      ) : null}
      <div className={styles.list}>
        {filtered.map((finding) => (
          <article key={finding.id} className={styles.card}>
            <div className={styles.cardHeader}>
              <strong>{finding.title}</strong>
              <span className={styles.badge}>{finding.severity}</span>
            </div>
            <p>{finding.reason}</p>
            <p>Registro: {finding.record_key}</p>
            <p>Observado: {finding.observed_value ?? "n/d"}</p>
            <p>Esperado: {finding.expected_value ?? "n/d"}</p>
            <details className={styles.details}>
              <summary>Ver evidencia</summary>
              <pre>{JSON.stringify(finding.evidence, null, 2)}</pre>
            </details>
          </article>
        ))}
      </div>
    </section>
  );
}
