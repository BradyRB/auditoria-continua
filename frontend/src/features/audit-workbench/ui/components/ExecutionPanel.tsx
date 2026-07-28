"use client";

import { useMemo, useState } from "react";

import type { AuditExecution, AuditTestDefinition } from "@/features/audit-workbench/domain/types";
import { formatDate } from "@/lib/api";

import styles from "./ExecutionPanel.module.css";

type ExecutionPanelProps = {
  selectedTest: AuditTestDefinition | null;
  executions: AuditExecution[];
  onRun: (parameters: Record<string, unknown>) => Promise<void>;
  onSelectExecution: (executionId: string) => void;
  selectedExecutionId: string | null;
  mappingsComplete: boolean;
};

export function ExecutionPanel({
  selectedTest,
  executions,
  onRun,
  onSelectExecution,
  selectedExecutionId,
  mappingsComplete,
}: ExecutionPanelProps) {
  const [toleranceAmount, setToleranceAmount] = useState("0");
  const [tolerancePercentage, setTolerancePercentage] = useState("0");
  const [running, setRunning] = useState(false);

  const visibleExecutions = useMemo(
    () =>
      selectedTest
        ? executions.filter((execution) => execution.test_code === selectedTest.code)
        : executions,
    [executions, selectedTest],
  );

  return (
    <section className={styles.panel}>
      <div className={styles.header}>
        <div>
          <h2 className={styles.title}>Ejecuciones</h2>
          <p className={styles.description}>Configura parámetros y ejecuta las pruebas piloto.</p>
        </div>
        {selectedTest ? <span className={styles.code}>{selectedTest.code}</span> : null}
      </div>
      {selectedTest ? (
        <div className={styles.controls}>
          {selectedTest.code === "C-30" ? (
            <div className={styles.parameters}>
              <label className={styles.field}>
                <span>Tolerancia absoluta</span>
                <input
                  className={styles.input}
                  type="number"
                  value={toleranceAmount}
                  onChange={(event) => setToleranceAmount(event.target.value)}
                />
              </label>
              <label className={styles.field}>
                <span>Tolerancia %</span>
                <input
                  className={styles.input}
                  type="number"
                  value={tolerancePercentage}
                  onChange={(event) => setTolerancePercentage(event.target.value)}
                />
              </label>
            </div>
          ) : (
            <p className={styles.helper}>La prueba C-16 no requiere parámetros adicionales.</p>
          )}
          <button
            className={styles.button}
            disabled={
              running ||
              !mappingsComplete ||
              !selectedTest ||
              !["C-16", "C-30"].includes(selectedTest.code)
            }
            onClick={async () => {
              if (!selectedTest) {
                return;
              }
              setRunning(true);
              try {
                await onRun(
                  selectedTest.code === "C-30"
                    ? {
                        tolerance_amount: Number(toleranceAmount || 0),
                        tolerance_percentage: Number(tolerancePercentage || 0),
                      }
                    : {},
                );
              } finally {
                setRunning(false);
              }
            }}
            type="button"
          >
            {running ? "Ejecutando..." : "Ejecutar prueba"}
          </button>
        </div>
      ) : (
        <p className={styles.helper}>Selecciona una prueba para ejecutar.</p>
      )}
      <div className={styles.list}>
        {visibleExecutions.length === 0 ? (
          <p className={styles.helper}>Aún no hay ejecuciones registradas.</p>
        ) : null}
        {visibleExecutions.map((execution) => (
          <button
            key={execution.id}
            className={`${styles.card} ${selectedExecutionId === execution.id ? styles.active : ""}`}
            onClick={() => onSelectExecution(execution.id)}
            type="button"
          >
            <strong>{execution.test_code}</strong>
            <span>{execution.status}</span>
            <span>{execution.exceptions_found ?? 0} hallazgos</span>
            <span>{formatDate(execution.started_at)}</span>
          </button>
        ))}
      </div>
    </section>
  );
}
