"use client";

import { useMemo, useState } from "react";

import {
  buildMappingRows,
  ColumnMappingEditor,
  isMappingComplete,
  type MappingRow,
} from "@/features/audit-wizard/ui/components/ColumnMappingEditor";
import { QualityReportPanel } from "@/features/audit-wizard/ui/components/QualityReportPanel";
import { SourceUploader } from "@/features/audit-wizard/ui/components/SourceUploader";
import { StatusMessage } from "@/features/audit-wizard/ui/components/StatusMessage";
import { StepPanel } from "@/features/audit-wizard/ui/components/StepPanel";
import { StepTabs, type StepTab } from "@/features/audit-wizard/ui/components/StepTabs";
import { WizardNav } from "@/features/audit-wizard/ui/components/WizardNav";
import { useWizard } from "@/features/audit-wizard/state/WizardContext";
import { api } from "@/lib/api";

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
  const [rows, setRows] = useState<MappingRow[]>(() => buildMappingRows(mappings));
  const [isSaving, setIsSaving] = useState(false);

  // Ajuste de estado derivado durante el render: cuando el backend devuelve
  // mapeos nuevos, la edición local se reconstruye a partir de ellos.
  const [syncedMappings, setSyncedMappings] = useState(mappings);
  if (mappings !== syncedMappings) {
    setSyncedMappings(mappings);
    setRows(buildMappingRows(mappings));
  }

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
  // Se evalúa el borrador local para que el usuario no quede atrapado esperando
  // un guardado que el propio botón de continuar va a hacer.
  const isMappingReady = isMappingComplete(rows);

  const tabs: StepTab[] = [
    { id: "cargar", label: "Cargar archivos", state: files.length > 0 ? "done" : "pending" },
    {
      id: "calidad",
      label: "Validar calidad",
      state: isQualityBlocked ? "blocked" : quality?.files.length ? "done" : "pending",
    },
    { id: "mapeo", label: "Mapear columnas", state: isMappingReady ? "done" : "pending" },
  ];

  const pendingFields = rows
    .filter((row) => !row.uploaded_file_id || !row.source_column || !row.confirmed)
    .map((row) => row.canonical_field);

  const blockedReason = isQualityBlocked
    ? "Hay archivos con incidencias bloqueantes de calidad."
    : files.length === 0
      ? "Carga al menos un archivo."
      : !isMappingReady
        ? `Falta mapear y confirmar: ${pendingFields.join(", ")}.`
        : null;

  /** Persiste el mapeo y sólo entonces avanza: el paso no se da por hecho antes de tiempo. */
  const handleContinue = async () => {
    setIsSaving(true);
    setError(null);
    try {
      await api.saveMappings(projectId, {
        test_code: testCode,
        mappings: rows
          .filter((row) => row.uploaded_file_id && row.source_column)
          .map((row) => ({
            uploaded_file_id: row.uploaded_file_id,
            canonical_field: row.canonical_field,
            source_column: row.source_column,
            transformation: null,
            confirmed: row.confirmed,
          })),
      });
      await refresh();
      goToStep("configuracion");
    } catch (saveError) {
      setError(saveError instanceof Error ? saveError.message : "No se pudo guardar el mapeo.");
      setSection("mapeo");
    } finally {
      setIsSaving(false);
    }
  };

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
            onChange={setRows}
            rows={rows}
          />
        ) : null}
      </div>

      <WizardNav
        blockedReason={blockedReason}
        isBusy={isSaving}
        nextLabel="Guardar y continuar a Configuración"
        onBack={() => goToStep("prueba")}
        onNext={() => void handleContinue()}
      />
    </StepPanel>
  );
}
