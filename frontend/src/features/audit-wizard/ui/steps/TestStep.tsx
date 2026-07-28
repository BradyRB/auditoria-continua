"use client";

import { useMemo, useState } from "react";

import { StatusMessage } from "@/features/audit-wizard/ui/components/StatusMessage";
import { StepPanel } from "@/features/audit-wizard/ui/components/StepPanel";
import { WizardNav } from "@/features/audit-wizard/ui/components/WizardNav";
import { useWizard } from "@/features/audit-wizard/state/WizardContext";
import { api } from "@/lib/api";

import styles from "./TestStep.module.css";

type Brief = {
  objective: string;
  scope: string;
  exception_criteria: string;
};

const EMPTY_BRIEF: Brief = { objective: "", scope: "", exception_criteria: "" };

export function TestStep() {
  const {
    catalog,
    configuration,
    projectId,
    testCode,
    selectTest,
    goToStep,
    refresh,
    setError,
  } = useWizard();

  const [query, setQuery] = useState("");
  const [brief, setBrief] = useState<Brief>(EMPTY_BRIEF);
  const [isSaving, setIsSaving] = useState(false);

  const definition = useMemo(
    () => catalog.find((item) => item.code === testCode) ?? null,
    [catalog, testCode],
  );

  // Ajuste de estado derivado durante el render: al cambiar de prueba se carga
  // el encargo guardado, o el objetivo del catálogo como punto de partida.
  const briefSource = configuration ?? definition ?? null;
  const [syncedSource, setSyncedSource] = useState<unknown>(briefSource);
  if (briefSource !== syncedSource) {
    setSyncedSource(briefSource);
    setBrief(
      testCode
        ? {
            objective: configuration?.objective ?? definition?.objective ?? "",
            scope: configuration?.scope ?? "",
            exception_criteria: configuration?.exception_criteria ?? "",
          }
        : EMPTY_BRIEF,
    );
  }

  const filteredCatalog = useMemo(() => {
    const normalized = query.trim().toLowerCase();
    if (!normalized) {
      return catalog;
    }
    return catalog.filter((item) =>
      `${item.code} ${item.name} ${item.description}`.toLowerCase().includes(normalized),
    );
  }, [catalog, query]);

  const isBriefComplete =
    brief.objective.trim().length > 0 &&
    brief.scope.trim().length > 0 &&
    brief.exception_criteria.trim().length > 0;

  const handleContinue = async () => {
    if (!projectId || !testCode || !isBriefComplete) {
      return;
    }
    setIsSaving(true);
    setError(null);
    try {
      await api.saveTestConfiguration(projectId, {
        test_code: testCode,
        objective: brief.objective.trim(),
        scope: brief.scope.trim(),
        exception_criteria: brief.exception_criteria.trim(),
        parameters: configuration?.parameters ?? {},
        periodicity: configuration?.periodicity ?? "on_demand",
        next_run_on: configuration?.next_run_on ?? null,
        // El paso 4 es quien confirma el alistamiento; aquí sólo se guarda el encargo.
        confirmed_ready: false,
      });
      await refresh();
      goToStep("datos");
    } catch (saveError) {
      setError(saveError instanceof Error ? saveError.message : "No se pudo guardar la prueba.");
    } finally {
      setIsSaving(false);
    }
  };

  const blockedReason = !testCode
    ? "Selecciona una prueba del catálogo."
    : !isBriefComplete
      ? "Completa objetivo, alcance y criterio de excepción."
      : null;

  return (
    <>
      <StepPanel
        description="Elige la prueba del catálogo de 26 pruebas de auditoría continua."
        title="Paso 2 · Seleccionar la prueba"
      >
        <label className={styles.search}>
          <span className={styles.srOnly}>Buscar prueba</span>
          <input
            className={styles.searchInput}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Buscar por código, nombre o propósito…"
            value={query}
          />
        </label>

        <div className={styles.catalog}>
          {filteredCatalog.map((item) => {
            const isSelected = item.code === testCode;
            return (
              <button
                aria-pressed={isSelected}
                className={`${styles.testCard} ${isSelected ? styles.testCardSelected : ""}`}
                key={item.code}
                onClick={() => selectTest(item.code)}
                type="button"
              >
                <span className={styles.testHeader}>
                  <span className={styles.testCode}>{item.code}</span>
                  <span className={styles.testCategory}>{item.category}</span>
                </span>
                <span className={styles.testName}>{item.name}</span>
                <span className={styles.testDescription}>{item.description}</span>
              </button>
            );
          })}
          {filteredCatalog.length === 0 ? (
            <StatusMessage tone="info">No hay pruebas para el filtro actual.</StatusMessage>
          ) : null}
        </div>
      </StepPanel>

      <StepPanel
        description="Estos tres campos definen el encargo y quedan impresos en el informe final."
        title="Paso 2 · Objetivo, alcance y criterio de excepción"
      >
        {!testCode ? (
          <StatusMessage tone="info">
            Selecciona una prueba arriba para definir su encargo.
          </StatusMessage>
        ) : (
          <div className={styles.brief}>
            {definition ? (
              <div className={styles.reference}>
                <p className={styles.referenceTitle}>Referencia del catálogo</p>
                <p className={styles.referenceText}>{definition.objective}</p>
                <p className={styles.referenceMeta}>
                  Fuentes requeridas: {definition.required_sources.join(", ")}
                </p>
              </div>
            ) : null}

            <label className={styles.field}>
              <span className={styles.label}>Objetivo</span>
              <span className={styles.hint}>Qué busca demostrar o descartar esta prueba.</span>
              <textarea
                className={styles.textarea}
                onChange={(event) => setBrief({ ...brief, objective: event.target.value })}
                rows={3}
                value={brief.objective}
              />
            </label>

            <label className={styles.field}>
              <span className={styles.label}>Alcance</span>
              <span className={styles.hint}>
                Período, unidades, productos o poblaciones que quedan dentro y fuera.
              </span>
              <textarea
                className={styles.textarea}
                onChange={(event) => setBrief({ ...brief, scope: event.target.value })}
                rows={3}
                value={brief.scope}
              />
            </label>

            <label className={styles.field}>
              <span className={styles.label}>Criterio de excepción</span>
              <span className={styles.hint}>
                Regla concreta que convierte un registro en excepción. Debe ser verificable.
              </span>
              <textarea
                className={styles.textarea}
                onChange={(event) =>
                  setBrief({ ...brief, exception_criteria: event.target.value })
                }
                rows={3}
                value={brief.exception_criteria}
              />
            </label>
          </div>
        )}

        <WizardNav
          blockedReason={blockedReason}
          isBusy={isSaving}
          nextLabel="Guardar y continuar a Datos"
          onBack={() => goToStep("proyecto")}
          onNext={() => void handleContinue()}
        />
      </StepPanel>
    </>
  );
}
