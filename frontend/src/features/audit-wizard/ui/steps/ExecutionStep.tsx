"use client";

import { useMemo, useState } from "react";
import { useRouter } from "next/navigation";

import type { AuditExecutionDetail } from "@/features/audit-workbench/domain/types";
import { PERIODICITY_LABELS } from "@/features/audit-wizard/domain/steps";
import { ReadinessChecklist } from "@/features/audit-wizard/ui/components/ReadinessChecklist";
import { StatusMessage } from "@/features/audit-wizard/ui/components/StatusMessage";
import { StepPanel } from "@/features/audit-wizard/ui/components/StepPanel";
import { WizardNav } from "@/features/audit-wizard/ui/components/WizardNav";
import { useWizard } from "@/features/audit-wizard/state/WizardContext";
import { api } from "@/lib/api";

import styles from "./ExecutionStep.module.css";

export function ExecutionStep() {
  const router = useRouter();
  const {
    projectId,
    testCode,
    project,
    catalog,
    configuration,
    quality,
    mappings,
    readiness,
    files,
    goToStep,
    refresh,
    setError,
  } = useWizard();

  const [isRunning, setIsRunning] = useState(false);
  const [execution, setExecution] = useState<AuditExecutionDetail | null>(null);

  const definition = useMemo(
    () => catalog.find((item) => item.code === testCode) ?? null,
    [catalog, testCode],
  );

  if (!projectId || !testCode) {
    return (
      <StepPanel title="Paso 5 · Ejecución">
        <StatusMessage title="Faltan pasos previos" tone="warning">
          Selecciona primero un proyecto y una prueba.
        </StatusMessage>
        <WizardNav nextLabel="Volver al inicio" onNext={() => goToStep("proyecto")} />
      </StepPanel>
    );
  }

  const parameterEntries = Object.entries(configuration?.parameters ?? {}).filter(
    ([key]) => key !== "executed_sql",
  );

  const handleRun = async () => {
    setIsRunning(true);
    setError(null);
    try {
      const result = await api.createExecution(projectId, { test_code: testCode, parameters: {} });
      setExecution(result);
      await refresh();
    } catch (runError) {
      setError(runError instanceof Error ? runError.message : "No se pudo ejecutar la prueba.");
    } finally {
      setIsRunning(false);
    }
  };

  return (
    <>
      <StepPanel
        description="Confirma que lo que se va a ejecutar corresponde al encargo definido."
        title="Paso 5 · Resumen de la prueba"
      >
        <dl className={styles.summary}>
          <div className={styles.row}>
            <dt>Proyecto</dt>
            <dd>{project?.name ?? "—"}</dd>
          </div>
          <div className={styles.row}>
            <dt>Prueba</dt>
            <dd>
              {testCode} — {definition?.name ?? "—"}
            </dd>
          </div>
          <div className={styles.row}>
            <dt>Objetivo</dt>
            <dd>{configuration?.objective ?? "No declarado"}</dd>
          </div>
          <div className={styles.row}>
            <dt>Alcance</dt>
            <dd>{configuration?.scope ?? "No declarado"}</dd>
          </div>
          <div className={styles.row}>
            <dt>Criterio de excepción</dt>
            <dd>{configuration?.exception_criteria ?? "No declarado"}</dd>
          </div>
          <div className={styles.row}>
            <dt>Periodicidad</dt>
            <dd>
              {PERIODICITY_LABELS[configuration?.periodicity ?? "on_demand"]}
              {configuration?.next_run_on ? ` · próxima: ${configuration.next_run_on}` : ""}
            </dd>
          </div>
          <div className={styles.row}>
            <dt>Archivos</dt>
            <dd>
              {files.length} cargado(s) · calidad {quality?.verdict ?? "sin evaluar"}
            </dd>
          </div>
          <div className={styles.row}>
            <dt>Mapeo</dt>
            <dd>
              {mappings?.is_complete
                ? `${mappings.required_fields.length} campos confirmados`
                : "Incompleto"}
            </dd>
          </div>
          <div className={styles.row}>
            <dt>Parámetros</dt>
            <dd>
              {parameterEntries.length === 0 ? (
                "Sin parámetros declarados"
              ) : (
                <ul className={styles.parameters}>
                  {parameterEntries.map(([key, value]) => (
                    <li key={key}>
                      <code>{key}</code>: {String(value)}
                    </li>
                  ))}
                </ul>
              )}
            </dd>
          </div>
        </dl>
      </StepPanel>

      <StepPanel
        description="La ejecución es determinística y no modifica ningún registro de origen."
        title="Paso 5 · Ejecutar"
      >
        {readiness?.is_ready ? (
          <StatusMessage title="La prueba está lista" tone="success">
            Todas las verificaciones bloqueantes pasaron.
          </StatusMessage>
        ) : (
          <>
            <StatusMessage title="La prueba todavía no puede ejecutarse" tone="warning">
              Resuelve las verificaciones pendientes en el paso de configuración.
            </StatusMessage>
            <ReadinessChecklist readiness={readiness} />
          </>
        )}

        {execution ? (
          <div className={styles.result}>
            <p className={styles.resultTitle}>Ejecución {execution.status}</p>
            <ul className={styles.resultList}>
              <li>
                Registros analizados: <strong>{execution.records_analyzed ?? 0}</strong>
              </li>
              <li>
                Excepciones detectadas: <strong>{execution.exceptions_found ?? 0}</strong>
              </li>
            </ul>
            <p className={styles.resultHint}>
              Las excepciones son indicios sujetos a revisión humana. Clasifícalas y adjunta
              evidencias en la pantalla de resultados.
            </p>
            <button
              className={styles.resultsButton}
              onClick={() =>
                router.push(`/resultados?project=${projectId}&execution=${execution.id}`)
              }
              type="button"
            >
              Ir a Resultados →
            </button>
          </div>
        ) : null}

        <WizardNav
          blockedReason={
            readiness?.is_ready ? null : "Completa las verificaciones bloqueantes para ejecutar."
          }
          isBusy={isRunning}
          nextLabel={execution ? "Volver a ejecutar" : "Ejecutar prueba"}
          onBack={() => goToStep("configuracion")}
          onNext={() => void handleRun()}
        />
      </StepPanel>
    </>
  );
}
