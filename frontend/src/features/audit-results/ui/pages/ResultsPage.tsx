"use client";

import { useCallback, useEffect, useMemo, useState, useTransition } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";

import type {
  AuditExecution,
  AuditProject,
  Finding,
  FindingClassification,
} from "@/features/audit-workbench/domain/types";
import type { AuditReport } from "@/features/audit-wizard/domain/types";
import { StatusMessage } from "@/features/audit-wizard/ui/components/StatusMessage";
import { StepPanel } from "@/features/audit-wizard/ui/components/StepPanel";
import { api } from "@/lib/api";

import { FindingCard } from "../components/FindingCard";
import { ReportPanel } from "../components/ReportPanel";
import { ResultsFilters, type ResultsFilterState } from "../components/ResultsFilters";
import { ResultsSummary } from "../components/ResultsSummary";
import styles from "./ResultsPage.module.css";

export function ResultsPage() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const projectId = searchParams.get("project");

  const [projects, setProjects] = useState<AuditProject[]>([]);
  const [executions, setExecutions] = useState<AuditExecution[]>([]);
  const [findings, setFindings] = useState<Finding[]>([]);
  const [reports, setReports] = useState<AuditReport[]>([]);
  const [error, setError] = useState<string | null>(null);
  // La transición reporta la carga sin necesidad de un setState síncrono en el efecto.
  const [isLoading, startLoading] = useTransition();
  const [filters, setFilters] = useState<ResultsFilterState>({
    executionId: searchParams.get("execution") ?? "",
    reviewStatus: "",
    classification: "",
  });

  const load = useCallback(async () => {
    try {
      const projectList = await api.listProjects();
      setProjects(projectList);

      if (!projectId) {
        setExecutions([]);
        setFindings([]);
        setReports([]);
        return;
      }

      const serverFilters: Record<string, string> = {};
      if (filters.reviewStatus) {
        serverFilters.review_status = filters.reviewStatus;
      }
      if (filters.classification) {
        serverFilters.classification = filters.classification;
      }

      const [executionList, findingList, reportList] = await Promise.all([
        api.listExecutions(projectId),
        api.listProjectFindings(projectId, serverFilters),
        api.listReports(projectId),
      ]);
      setExecutions(executionList);
      setFindings(findingList);
      setReports(reportList);
      setError(null);
    } catch (loadError) {
      setError(
        loadError instanceof Error ? loadError.message : "No se pudieron cargar los resultados.",
      );
    }
  }, [filters.classification, filters.reviewStatus, projectId]);

  useEffect(() => {
    startLoading(async () => {
      await load();
    });
  }, [load, startLoading]);

  // La ejecución filtra en cliente para no recargar al cambiarla.
  const visibleFindings = useMemo(
    () =>
      filters.executionId
        ? findings.filter((item) => item.execution_id === filters.executionId)
        : findings,
    [filters.executionId, findings],
  );

  const handleClassify = async (
    findingId: string,
    classification: FindingClassification,
    note: string,
  ) => {
    try {
      const updated = await api.reviewFinding(findingId, {
        classification,
        reviewer_note: note,
      });
      setFindings((current) =>
        current.map((item) => (item.id === findingId ? updated : item)),
      );
    } catch (reviewError) {
      setError(
        reviewError instanceof Error ? reviewError.message : "No se pudo clasificar el hallazgo.",
      );
    }
  };

  const handleAttachEvidence = async (findingId: string, file: File, note: string) => {
    try {
      await api.attachEvidence(findingId, file, note);
      await load();
    } catch (attachError) {
      setError(
        attachError instanceof Error ? attachError.message : "No se pudo adjuntar la evidencia.",
      );
    }
  };

  const handleDeleteEvidence = async (evidenceId: string) => {
    try {
      await api.deleteEvidence(evidenceId);
      await load();
    } catch (deleteError) {
      setError(
        deleteError instanceof Error ? deleteError.message : "No se pudo eliminar la evidencia.",
      );
    }
  };

  const handleGenerateReport = async (title: string, includeDismissed: boolean) => {
    if (!filters.executionId) {
      return;
    }
    try {
      await api.generateReport(filters.executionId, {
        title: title || undefined,
        include_dismissed: includeDismissed,
      });
      await load();
    } catch (reportError) {
      setError(
        reportError instanceof Error ? reportError.message : "No se pudo generar el informe.",
      );
    }
  };

  const selectedProject = projects.find((item) => item.id === projectId) ?? null;
  const pendingClassification = visibleFindings.filter(
    (item) => item.classification === null,
  ).length;

  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <div>
          <p className={styles.eyebrow}>Paso 6 · Pantalla independiente</p>
          <h1 className={styles.title}>Resultados</h1>
          <p className={styles.subtitle}>
            {selectedProject
              ? `${selectedProject.name} · ${selectedProject.organization ?? "Sin organización"}`
              : "Revisa excepciones, clasifica hallazgos, adjunta evidencias y genera el informe."}
          </p>
        </div>

        <div className={styles.headerActions}>
          <Link className={styles.linkGhost} href="/">
            Dashboard
          </Link>
          <Link
            className={styles.linkGhost}
            href={projectId ? `/wizard/proyecto?project=${projectId}` : "/wizard/proyecto"}
          >
            Asistente
          </Link>
        </div>
      </header>

      {error ? (
        <StatusMessage title="No se pudo completar la operación" tone="danger">
          {error}
        </StatusMessage>
      ) : null}

      <StepPanel
        description="Los resultados siempre se leen en el contexto de un proyecto."
        title="Proyecto"
      >
        <label className={styles.projectField}>
          <span className={styles.projectLabel}>Proyecto</span>
          <select
            className={styles.projectSelect}
            onChange={(event) => {
              const nextId = event.target.value;
              router.push(nextId ? `/resultados?project=${nextId}` : "/resultados");
            }}
            value={projectId ?? ""}
          >
            <option value="">Selecciona un proyecto…</option>
            {projects.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </select>
        </label>
      </StepPanel>

      {!projectId ? (
        <StatusMessage title="Selecciona un proyecto" tone="info">
          Elige un proyecto para revisar sus excepciones.
        </StatusMessage>
      ) : (
        <>
          <StepPanel
            description="Filtra por ejecución, estado de revisión o clasificación."
            title="Revisar excepciones"
          >
            <ResultsFilters executions={executions} onChange={setFilters} value={filters} />
            <ResultsSummary findings={visibleFindings} />
          </StepPanel>

          <div className={styles.findings}>
            {isLoading ? <StatusMessage tone="info">Cargando excepciones…</StatusMessage> : null}

            {!isLoading && visibleFindings.length === 0 ? (
              <StatusMessage title="Sin excepciones para los filtros actuales" tone="info">
                Ejecuta una prueba desde el asistente o ajusta los filtros.
              </StatusMessage>
            ) : null}

            {visibleFindings.map((finding) => (
              <FindingCard
                finding={finding}
                key={finding.id}
                onAttachEvidence={handleAttachEvidence}
                onClassify={handleClassify}
                onDeleteEvidence={handleDeleteEvidence}
              />
            ))}
          </div>

          <StepPanel
            description="El informe consolida el encargo, el resumen de ejecución y el detalle clasificado de cada excepción."
            title="Generar informe"
          >
            <ReportPanel
              executionId={filters.executionId || null}
              onGenerate={handleGenerateReport}
              pendingClassification={pendingClassification}
              reports={reports}
            />
          </StepPanel>
        </>
      )}
    </div>
  );
}
