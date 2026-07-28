"use client";

import { useCallback, useEffect, useMemo, useState, useTransition } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";

import type {
  AuditProject,
  AuditTestDefinition,
  DataSource,
  ProjectMappings,
  UploadedFile,
} from "@/features/audit-workbench/domain/types";
import type {
  ProjectQualityReport,
  TestConfiguration,
  TestReadiness,
  WizardStepId,
} from "@/features/audit-wizard/domain/types";
import { getStep } from "@/features/audit-wizard/domain/steps";
import { api } from "@/lib/api";

import { WizardContextProvider, type WizardContextValue } from "./WizardContext";

type WizardProviderProps = {
  children: React.ReactNode;
};

export function WizardProvider({ children }: WizardProviderProps) {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();

  const projectId = searchParams.get("project");
  const testCode = searchParams.get("test");

  const [projects, setProjects] = useState<AuditProject[]>([]);
  const [catalog, setCatalog] = useState<AuditTestDefinition[]>([]);
  const [project, setProject] = useState<AuditProject | null>(null);
  const [sources, setSources] = useState<DataSource[]>([]);
  const [files, setFiles] = useState<UploadedFile[]>([]);
  const [quality, setQuality] = useState<ProjectQualityReport | null>(null);
  const [configuration, setConfiguration] = useState<TestConfiguration | null>(null);
  const [mappings, setMappings] = useState<ProjectMappings | null>(null);
  const [readiness, setReadiness] = useState<TestReadiness | null>(null);
  const [error, setError] = useState<string | null>(null);
  // La transición reporta la carga sin necesidad de un setState síncrono en el efecto.
  const [isLoading, startLoading] = useTransition();

  const buildHref = useCallback(
    (path: string, nextProject: string | null, nextTest: string | null) => {
      const params = new URLSearchParams();
      if (nextProject) {
        params.set("project", nextProject);
      }
      if (nextTest) {
        params.set("test", nextTest);
      }
      const query = params.toString();
      return query ? `${path}?${query}` : path;
    },
    [],
  );

  const load = useCallback(async () => {
    try {
      const [projectList, testList] = await Promise.all([api.listProjects(), api.listTests()]);
      setProjects(projectList);
      setCatalog(testList);

      if (!projectId) {
        setProject(null);
        setSources([]);
        setFiles([]);
        setQuality(null);
        setConfiguration(null);
        setMappings(null);
        setReadiness(null);
        return;
      }

      const [projectDetail, sourceList, fileList, qualityReport] = await Promise.all([
        api.getProject(projectId),
        api.listSources(projectId),
        api.listFiles(projectId),
        api.getProjectQuality(projectId),
      ]);
      setProject(projectDetail);
      setSources(sourceList);
      setFiles(fileList);
      setQuality(qualityReport);

      if (!testCode) {
        setConfiguration(null);
        setMappings(null);
        setReadiness(null);
        return;
      }

      const [mappingState, readinessState] = await Promise.all([
        api.getMappings(projectId, testCode),
        api.getTestReadiness(projectId, testCode),
      ]);
      setMappings(mappingState);
      setReadiness(readinessState);

      // La configuración puede no existir todavía: el paso 2 aún no se guardó.
      try {
        setConfiguration(await api.getTestConfiguration(projectId, testCode));
      } catch {
        setConfiguration(null);
      }
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : "No se pudo cargar el asistente.");
    }
  }, [projectId, testCode]);

  useEffect(() => {
    startLoading(async () => {
      await load();
    });
  }, [load, startLoading]);

  const selectProject = useCallback(
    (nextProjectId: string) => {
      // Cambiar de proyecto invalida la prueba seleccionada.
      router.push(buildHref(pathname, nextProjectId, null));
    },
    [buildHref, pathname, router],
  );

  const selectTest = useCallback(
    (nextTestCode: string) => {
      router.push(buildHref(pathname, projectId, nextTestCode));
    },
    [buildHref, pathname, projectId, router],
  );

  const goToStep = useCallback(
    (step: WizardStepId) => {
      router.push(buildHref(getStep(step).path, projectId, testCode));
    },
    [buildHref, projectId, router, testCode],
  );

  const value = useMemo<WizardContextValue>(
    () => ({
      projectId,
      testCode,
      project,
      projects,
      sources,
      files,
      catalog,
      configuration,
      quality,
      mappings,
      readiness,
      isLoading,
      error,
      selectProject,
      selectTest,
      goToStep,
      refresh: load,
      setError,
    }),
    [
      catalog,
      configuration,
      error,
      files,
      goToStep,
      isLoading,
      load,
      mappings,
      project,
      projectId,
      projects,
      quality,
      readiness,
      selectProject,
      selectTest,
      sources,
      testCode,
    ],
  );

  return <WizardContextProvider value={value}>{children}</WizardContextProvider>;
}
