"use client";

import { useState } from "react";

import { PERIODICITY_LABELS, PERIODICITY_OPTIONS } from "@/features/audit-wizard/domain/steps";
import type { Periodicity } from "@/features/audit-wizard/domain/types";
import { ParameterEditor } from "@/features/audit-wizard/ui/components/ParameterEditor";
import { ReadinessChecklist } from "@/features/audit-wizard/ui/components/ReadinessChecklist";
import { StatusMessage } from "@/features/audit-wizard/ui/components/StatusMessage";
import { StepPanel } from "@/features/audit-wizard/ui/components/StepPanel";
import { StepTabs, type StepTab } from "@/features/audit-wizard/ui/components/StepTabs";
import { WizardNav } from "@/features/audit-wizard/ui/components/WizardNav";
import { useWizard } from "@/features/audit-wizard/state/WizardContext";
import { api } from "@/lib/api";

import styles from "./ConfigurationStep.module.css";

type SectionId = "parametros" | "periodicidad" | "alistamiento";
type ParameterEntry = { key: string; value: string };

function toEntries(parameters: Record<string, unknown>): ParameterEntry[] {
  return Object.entries(parameters)
    // Estos campos los agrega el motor al ejecutar; no son parámetros editables.
    .filter(([key]) => key !== "executed_sql" && key !== "rule_result")
    .map(([key, value]) => ({
      key,
      value:
        value !== null && typeof value === "object"
          ? JSON.stringify(value)
          : String(value ?? ""),
    }));
}

/** Conserva el tipo numérico o booleano cuando el texto lo permite. */
function toParameters(entries: ParameterEntry[]): Record<string, unknown> {
  const result: Record<string, unknown> = {};
  for (const entry of entries) {
    const raw = entry.value.trim();
    if (raw === "true" || raw === "false") {
      result[entry.key] = raw === "true";
    } else if (raw !== "" && !Number.isNaN(Number(raw))) {
      result[entry.key] = Number(raw);
    } else if (
      (raw.startsWith("{") && raw.endsWith("}")) ||
      (raw.startsWith("[") && raw.endsWith("]"))
    ) {
      try {
        result[entry.key] = JSON.parse(raw);
      } catch {
        result[entry.key] = raw;
      }
    } else {
      result[entry.key] = raw;
    }
  }
  return result;
}

export function ConfigurationStep() {
  const { projectId, testCode, configuration, readiness, goToStep, refresh, setError } =
    useWizard();

  const [section, setSection] = useState<SectionId>("parametros");
  const [entries, setEntries] = useState<ParameterEntry[]>([]);
  const [periodicity, setPeriodicity] = useState<Periodicity>("on_demand");
  const [nextRunOn, setNextRunOn] = useState("");
  const [confirmedReady, setConfirmedReady] = useState(false);
  const [isSaving, setIsSaving] = useState(false);

  // Ajuste de estado derivado durante el render: el formulario refleja la
  // configuración recién traída del backend sin un efecto adicional.
  const [syncedConfiguration, setSyncedConfiguration] = useState(configuration);
  if (configuration !== syncedConfiguration) {
    setSyncedConfiguration(configuration);
    setEntries(toEntries(configuration?.parameters ?? {}));
    setPeriodicity(configuration?.periodicity ?? "on_demand");
    setNextRunOn(configuration?.next_run_on ?? "");
    setConfirmedReady(configuration?.confirmed_ready ?? false);
  }

  if (!projectId || !testCode) {
    return (
      <StepPanel title="Paso 4 · Configuración">
        <StatusMessage title="Faltan pasos previos" tone="warning">
          Selecciona primero un proyecto y una prueba.
        </StatusMessage>
        <WizardNav nextLabel="Volver al inicio" onNext={() => goToStep("proyecto")} />
      </StepPanel>
    );
  }

  const handleSave = async (advance: boolean) => {
    setIsSaving(true);
    setError(null);
    try {
      const saved = await api.saveTestConfiguration(projectId, {
        test_code: testCode,
        objective: configuration?.objective ?? null,
        scope: configuration?.scope ?? null,
        exception_criteria: configuration?.exception_criteria ?? null,
        parameters: toParameters(entries),
        periodicity,
        next_run_on: nextRunOn || null,
        confirmed_ready: confirmedReady,
      });
      await refresh();

      if (advance && saved.confirmed_ready) {
        goToStep("ejecucion");
      } else if (advance && !saved.confirmed_ready) {
        setError(
          "La prueba no pudo confirmarse como lista. Revisa las verificaciones pendientes.",
        );
        setSection("alistamiento");
      }
    } catch (saveError) {
      setError(
        saveError instanceof Error ? saveError.message : "No se pudo guardar la configuración.",
      );
    } finally {
      setIsSaving(false);
    }
  };

  const canConfirm = readiness?.is_ready ?? false;
  const blockedReason = !canConfirm
    ? "Aún hay verificaciones bloqueantes sin resolver."
    : !confirmedReady
      ? "Marca la casilla de confirmación para avanzar a la ejecución."
      : null;

  const tabs: StepTab[] = [
    {
      id: "parametros",
      label: "Parámetros",
      state: entries.length > 0 ? "done" : "pending",
    },
    { id: "periodicidad", label: "Periodicidad", state: periodicity ? "done" : "pending" },
    {
      id: "alistamiento",
      label: "Prueba lista",
      state: confirmedReady ? "done" : canConfirm ? "pending" : "blocked",
    },
  ];

  const descriptions: Record<SectionId, string> = {
    parametros:
      "Los umbrales y políticas los define la organización. El motor no asume valores por defecto.",
    periodicidad:
      "Define cada cuánto se repite la prueba dentro del programa de auditoría continua.",
    alistamiento:
      "La prueba sólo puede declararse lista cuando todas las verificaciones bloqueantes pasan.",
  };

  return (
    <StepPanel description={descriptions[section]} title="Paso 4 · Configuración">
      <StepTabs activeId={section} onSelect={(id) => setSection(id as SectionId)} tabs={tabs} />

      <div className={styles.section}>
        {section === "parametros" ? (
          <ParameterEditor entries={entries} onChange={setEntries} />
        ) : null}

        {section === "periodicidad" ? (
          <div className={styles.scheduleGrid}>
            <label className={styles.field}>
              <span className={styles.label}>Frecuencia</span>
              <select
                className={styles.select}
                onChange={(event) => setPeriodicity(event.target.value as Periodicity)}
                value={periodicity}
              >
                {PERIODICITY_OPTIONS.map((option) => (
                  <option key={option} value={option}>
                    {PERIODICITY_LABELS[option]}
                  </option>
                ))}
              </select>
            </label>

            <label className={styles.field}>
              <span className={styles.label}>Próxima ejecución prevista</span>
              <input
                className={styles.select}
                onChange={(event) => setNextRunOn(event.target.value)}
                type="date"
                value={nextRunOn}
              />
            </label>
          </div>
        ) : null}

        {section === "alistamiento" ? (
          <>
            <ReadinessChecklist readiness={readiness} />
            <label className={`${styles.confirm} ${canConfirm ? "" : styles.confirmDisabled}`}>
              <input
                checked={confirmedReady}
                disabled={!canConfirm}
                onChange={(event) => setConfirmedReady(event.target.checked)}
                type="checkbox"
              />
              <span>
                Confirmo que esta prueba está lista para ejecutarse con los datos, el mapeo y los
                parámetros revisados.
              </span>
            </label>
          </>
        ) : null}
      </div>

      <WizardNav
        blockedReason={blockedReason}
        isBusy={isSaving}
        nextLabel="Confirmar y continuar a Ejecución"
        onBack={() => goToStep("datos")}
        onNext={() => void handleSave(true)}
        onSecondary={() => void handleSave(false)}
        secondaryLabel="Guardar sin avanzar"
      />
    </StepPanel>
  );
}
