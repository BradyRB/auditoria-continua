"use client";

import { useMemo } from "react";

import { ColumnMappingEditor } from "@/features/audit-wizard/ui/components/ColumnMappingEditor";
import { QualityReportPanel } from "@/features/audit-wizard/ui/components/QualityReportPanel";
import { SourceUploader } from "@/features/audit-wizard/ui/components/SourceUploader";
import { StatusMessage } from "@/features/audit-wizard/ui/components/StatusMessage";
import { StepPanel } from "@/features/audit-wizard/ui/components/StepPanel";
import { WizardNav } from "@/features/audit-wizard/ui/components/WizardNav";
import { useWizard } from "@/features/audit-wizard/state/WizardContext";

export function DataStep() {
  const {
    projectId,
    testCode,
    catalog,
    sources,
    files,
    quality,
    mappings,
    goToStep,
    refresh,
    setError,
  } = useWizard();

  const definition = useMemo(
    () => catalog.find((item) => item.code === testCode) ?? null,
    [catalog, testCode],
  );

  if (!projectId || !testCode) {
    return (
      <StepPanel title="Paso 3 · Datos">
        <StatusMessage title="Faltan pasos previos" tone="warning">
          Selecciona primero un proyecto y una prueba.
        </StatusMessage>
        <WizardNav nextLabel="Volver al inicio" onNext={() => goToStep("proyecto")} />
      </StepPanel>
    );
  }

  const isQualityBlocked = quality?.verdict === "blocked";
  const isMappingComplete = mappings?.is_complete ?? false;

  const blockedReason = isQualityBlocked
    ? "Hay archivos con incidencias bloqueantes de calidad."
    : !isMappingComplete
      ? `Faltan campos por mapear y confirmar: ${(mappings?.missing_fields ?? []).join(", ")}.`
      : null;

  return (
    <>
      <StepPanel
        description="Registra las fuentes que exige la prueba y carga sus archivos. Cada carga se normaliza y perfila automáticamente."
        title="Paso 3 · Cargar archivos"
      >
        <SourceUploader
          definition={definition}
          files={files}
          onChanged={refresh}
          onError={setError}
          projectId={projectId}
          sources={sources}
        />
      </StepPanel>

      <StepPanel
        description="La validación se calcula sobre el perfilado real de cada archivo: nulos, columnas constantes y duplicados."
        title="Paso 3 · Validar calidad"
      >
        <QualityReportPanel quality={quality} />
      </StepPanel>

      <StepPanel
        description="Cada campo canónico que necesita la prueba debe apuntar a una columna real y quedar confirmado por una persona."
        title="Paso 3 · Mapear columnas"
      >
        <ColumnMappingEditor
          files={files}
          mappings={mappings}
          onError={setError}
          onSaved={refresh}
          projectId={projectId}
          testCode={testCode}
        />

        <WizardNav
          blockedReason={blockedReason}
          nextLabel="Continuar a Configuración"
          onBack={() => goToStep("prueba")}
          onNext={() => goToStep("configuracion")}
        />
      </StepPanel>
    </>
  );
}
