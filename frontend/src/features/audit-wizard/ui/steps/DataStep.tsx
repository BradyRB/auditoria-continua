"use client";

import { useMemo, useState } from "react";

import { ColumnMappingEditor } from "@/features/audit-wizard/ui/components/ColumnMappingEditor";
import { QualityReportPanel } from "@/features/audit-wizard/ui/components/QualityReportPanel";
import { SourceUploader } from "@/features/audit-wizard/ui/components/SourceUploader";
import { StatusMessage } from "@/features/audit-wizard/ui/components/StatusMessage";
import { StepPanel } from "@/features/audit-wizard/ui/components/StepPanel";
import { StepTabs, type StepTab } from "@/features/audit-wizard/ui/components/StepTabs";
import { WizardNav } from "@/features/audit-wizard/ui/components/WizardNav";
import { useWizard } from "@/features/audit-wizard/state/WizardContext";

import styles from "./DataStep.module.css";

type SectionId = "cargar" | "calidad" | "mapeo";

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

  const [section, setSection] = useState<SectionId>("cargar");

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

  const tabs: StepTab[] = [
    {
      id: "cargar",
      label: "Cargar archivos",
      state: files.length > 0 ? "done" : "pending",
    },
    {
      id: "calidad",
      label: "Validar calidad",
      state: isQualityBlocked ? "blocked" : quality?.files.length ? "done" : "pending",
    },
    {
      id: "mapeo",
      label: "Mapear columnas",
      state: isMappingComplete ? "done" : "pending",
    },
  ];

  const blockedReason = isQualityBlocked
    ? "Hay archivos con incidencias bloqueantes de calidad."
    : !isMappingComplete
      ? `Faltan campos por mapear y confirmar: ${(mappings?.missing_fields ?? []).join(", ")}.`
      : null;

  const descriptions: Record<SectionId, string> = {
    cargar:
      "Registra las fuentes que exige la prueba y carga sus archivos. Cada carga se normaliza y perfila automáticamente.",
    calidad:
      "La validación se calcula sobre el perfilado real de cada archivo: nulos, columnas constantes y duplicados.",
    mapeo:
      "Cada campo canónico que necesita la prueba debe apuntar a una columna real y quedar confirmado por una persona.",
  };

  return (
    <StepPanel description={descriptions[section]} title="Paso 3 · Datos">
      <StepTabs activeId={section} onSelect={(id) => setSection(id as SectionId)} tabs={tabs} />

      <div className={styles.section}>
        {section === "cargar" ? (
          <SourceUploader
            definition={definition}
            files={files}
            onChanged={refresh}
            onError={setError}
            projectId={projectId}
            sources={sources}
          />
        ) : null}

        {section === "calidad" ? <QualityReportPanel quality={quality} /> : null}

        {section === "mapeo" ? (
          <ColumnMappingEditor
            files={files}
            mappings={mappings}
            onError={setError}
            onSaved={refresh}
            projectId={projectId}
            testCode={testCode}
          />
        ) : null}
      </div>

      <WizardNav
        blockedReason={blockedReason}
        nextLabel="Continuar a Configuración"
        onBack={() => goToStep("prueba")}
        onNext={() => goToStep("configuracion")}
      />
    </StepPanel>
  );
}
