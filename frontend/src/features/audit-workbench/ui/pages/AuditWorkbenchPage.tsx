"use client";

import { useCallback, useEffect, useMemo, useRef, useState, useTransition } from "react";

import type {
  AuditExecution,
  AuditProject,
  AuditTestDefinition,
  DataSource,
  FieldMapping,
  FileProfile,
  Finding,
  ProjectMappings,
  UploadedFile,
} from "@/features/audit-workbench/domain/types";
import { api } from "@/lib/api";

import { DashboardSidebar } from "../components/DashboardSidebar";
import { FindingsOverviewCard } from "../components/FindingsOverviewCard";
import { ExecutionPanel } from "../components/ExecutionPanel";
import { FileInventory } from "../components/FileInventory";
import { FileProfilePanel } from "../components/FileProfilePanel";
import { FindingsPanel } from "../components/FindingsPanel";
import { MappingEditor } from "../components/MappingEditor";
import { ProjectSummaryCard } from "../components/ProjectSummaryCard";
import { SourcePanel } from "../components/SourcePanel";
import { StatsStrip } from "../components/StatsStrip";
import { TestCatalogPanel } from "../components/TestCatalogPanel";
import { TestsOverviewCard } from "../components/TestsOverviewCard";
import { UploadDashboardCard } from "../components/UploadDashboardCard";
import styles from "./AuditWorkbenchPage.module.css";

export function AuditWorkbenchPage() {
  const [healthState, setHealthState] = useState<"loading" | "connected" | "error">(
    "loading",
  );
  const [projects, setProjects] = useState<AuditProject[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState<string | null>(null);
  const [selectedProject, setSelectedProject] = useState<AuditProject | null>(null);
  const [sources, setSources] = useState<DataSource[]>([]);
  const [files, setFiles] = useState<UploadedFile[]>([]);
  const [tests, setTests] = useState<AuditTestDefinition[]>([]);
  const [selectedTestCode, setSelectedTestCode] = useState<string | null>(null);
  const [mappings, setMappings] = useState<ProjectMappings | null>(null);
  const [executions, setExecutions] = useState<AuditExecution[]>([]);
  const [selectedExecutionId, setSelectedExecutionId] = useState<string | null>(null);
  const [findings, setFindings] = useState<Finding[]>([]);
  const [recentFindings, setRecentFindings] = useState<Finding[]>([]);
  const [selectedFileId, setSelectedFileId] = useState<string | null>(null);
  const [fileProfile, setFileProfile] = useState<FileProfile | null>(null);
  const [notice, setNotice] = useState("");
  const [, startInitializing] = useTransition();
  const operationsRef = useRef<HTMLDivElement | null>(null);
  const catalogRef = useRef<HTMLDivElement | null>(null);
  const findingsRef = useRef<HTMLDivElement | null>(null);

  const selectedTest = useMemo(
    () => tests.find((test) => test.code === selectedTestCode) ?? null,
    [selectedTestCode, tests],
  );

  // Los efectos sólo disparan la carga. El vaciado se deriva de la selección
  // actual, en vez de escribir estado de forma síncrona dentro del efecto.
  const visibleMappings = selectedProjectId && selectedTestCode ? mappings : null;
  const visibleFindings = selectedExecutionId ? findings : [];
  const visibleRecentFindings = executions.length > 0 ? recentFindings : [];
  const visibleFileProfile = selectedFileId ? fileProfile : null;

  const refreshProject = useCallback(async (projectId: string) => {
    const [project, loadedSources, loadedFiles, loadedExecutions] = await Promise.all([
      api.getProject(projectId),
      api.listSources(projectId),
      api.listFiles(projectId),
      api.listExecutions(projectId),
    ]);
    setSelectedProject(project);
    setSources(loadedSources);
    setFiles(loadedFiles);
    setExecutions(loadedExecutions);
    setSelectedFileId(loadedFiles[0]?.id ?? null);
    setSelectedExecutionId(loadedExecutions[0]?.id ?? null);
  }, []);

  const initialize = useCallback(async () => {
    try {
      const [health, loadedTests, loadedProjects] = await Promise.all([
        api.health(),
        api.listTests(),
        api.listProjects(),
      ]);
      setHealthState(health.status === "ok" ? "connected" : "error");
      setTests(loadedTests);
      setProjects(loadedProjects);
      setSelectedTestCode(
        loadedTests.find((item) => item.code === "C-16")?.code ?? loadedTests[0]?.code ?? null,
      );
      const firstProjectId = loadedProjects[0]?.id ?? null;
      setSelectedProjectId(firstProjectId);
      if (firstProjectId) {
        await refreshProject(firstProjectId);
      }
    } catch {
      setHealthState("error");
    }
  }, [refreshProject]);

  useEffect(() => {
    // La carga inicial se marca como transición para no escribir estado de
    // forma síncrona dentro del efecto.
    startInitializing(async () => {
      await initialize();
    });
  }, [initialize, startInitializing]);

  useEffect(() => {
    if (!selectedProjectId || !selectedTestCode) {
      return;
    }
    void api.getMappings(selectedProjectId, selectedTestCode).then(setMappings);
  }, [selectedProjectId, selectedTestCode]);

  useEffect(() => {
    if (!selectedExecutionId) {
      return;
    }
    void api.getExecutionFindings(selectedExecutionId).then(setFindings);
  }, [selectedExecutionId]);

  useEffect(() => {
    if (executions.length === 0) {
      return;
    }

    void Promise.all(
      executions.slice(0, 3).map((execution) => api.getExecutionFindings(execution.id)),
    ).then((groups) => {
      const flattened = groups
        .flat()
        .sort((left, right) => right.created_at.localeCompare(left.created_at));
      setRecentFindings(flattened);
    });
  }, [executions]);

  useEffect(() => {
    if (!selectedFileId) {
      return;
    }
    void api.getFileProfile(selectedFileId).then(setFileProfile);
  }, [selectedFileId]);

  return (
    <main className={styles.page}>
      <div className={styles.appFrame}>
        <DashboardSidebar
          projects={projects}
          selectedProjectId={selectedProjectId}
          onSelectProject={(projectId) => {
            setSelectedProjectId(projectId);
            void refreshProject(projectId);
          }}
          onCreateProject={async (value) => {
            const created = await api.createProject({
              ...value,
              organization: value.organization || null,
              description: value.description || null,
              period_start: value.period_start || null,
              period_end: value.period_end || null,
              status: "draft",
            });
            const loadedProjects = await api.listProjects();
            setProjects(loadedProjects);
            setSelectedProjectId(created.id);
            await refreshProject(created.id);
            setNotice("Proyecto creado.");
          }}
        />

        <div className={styles.content}>
          <section className={styles.hero}>
            <div>
              <h1 className={styles.title}>Flujo inicial de auditoría continua</h1>
              <p className={styles.subtitle}>Selecciona o crea un proyecto para comenzar</p>
            </div>
            <StatsStrip
              backendConnected={healthState === "connected"}
              executionsCount={executions.length}
              filesCount={files.length}
              sourcesCount={sources.length}
            />
          </section>

          {notice ? <div className={styles.notice}>{notice}</div> : null}

          <div className={styles.dashboardGrid}>
            <ProjectSummaryCard
              project={selectedProject}
              onOpenDetails={() => operationsRef.current?.scrollIntoView({ behavior: "smooth" })}
            />
            <UploadDashboardCard
              sources={sources}
              onUpload={async (dataSourceId, file) => {
                if (!selectedProjectId) {
                  return;
                }
                await api.uploadFile(selectedProjectId, dataSourceId, file);
                await refreshProject(selectedProjectId);
                if (selectedTestCode) {
                  setMappings(await api.getMappings(selectedProjectId, selectedTestCode));
                }
                setNotice("Archivo procesado.");
              }}
            />
            <TestsOverviewCard
              onOpenCatalog={() => catalogRef.current?.scrollIntoView({ behavior: "smooth" })}
              onSelectTest={setSelectedTestCode}
              selectedTestCode={selectedTestCode}
              tests={tests}
            />
            <FindingsOverviewCard
              findings={visibleRecentFindings}
              onOpenAll={() => findingsRef.current?.scrollIntoView({ behavior: "smooth" })}
            />
          </div>

          <div className={styles.workspace} ref={operationsRef}>
            <section className={styles.workspaceHeader}>
              <div>
                <p className={styles.workspaceEyebrow}>Mesa operativa</p>
                <h2>Detalle del flujo</h2>
              </div>
            </section>

            <div className={styles.workspaceGrid}>
              <SourcePanel
                sources={sources}
                suggestedSourceTypes={selectedTest?.required_sources ?? []}
                onSubmit={async (value) => {
                  if (!selectedProjectId) {
                    return;
                  }
                  await api.createSource(selectedProjectId, value);
                  await refreshProject(selectedProjectId);
                  setNotice("Fuente registrada.");
                }}
              />
              <FileInventory
                files={files}
                selectedFileId={selectedFileId}
                onSelectFile={setSelectedFileId}
              />
            </div>

            <div className={styles.workspaceGrid}>
              <FileProfilePanel profile={visibleFileProfile} />
              <MappingEditor
                files={files}
                mappings={visibleMappings}
                selectedTestCode={selectedTestCode}
                onSave={async (payload: FieldMapping[]) => {
                  if (!selectedProjectId || !selectedTestCode) {
                    return;
                  }
                  const response = await api.saveMappings(selectedProjectId, {
                    test_code: selectedTestCode,
                    mappings: payload,
                  });
                  setMappings(response);
                  setNotice("Mapeos guardados.");
                }}
              />
            </div>

            <div className={styles.workspaceGrid}>
              <div ref={catalogRef}>
                <TestCatalogPanel
                  tests={tests}
                  selectedTestCode={selectedTestCode}
                  onSelectTest={setSelectedTestCode}
                />
              </div>
              <ExecutionPanel
                selectedTest={selectedTest}
                executions={executions}
                selectedExecutionId={selectedExecutionId}
                mappingsComplete={mappings?.is_complete ?? false}
                onSelectExecution={setSelectedExecutionId}
                onRun={async (parameters) => {
                  if (!selectedProjectId || !selectedTestCode) {
                    return;
                  }
                  const execution = await api.createExecution(selectedProjectId, {
                    test_code: selectedTestCode,
                    parameters,
                  });
                  await refreshProject(selectedProjectId);
                  setSelectedExecutionId(execution.id);
                  setFindings(execution.findings);
                  setNotice("Ejecución completada.");
                }}
              />
            </div>

            <div ref={findingsRef}>
              <FindingsPanel findings={visibleFindings} />
            </div>
          </div>
        </div>
      </div>
    </main>
  );
}
