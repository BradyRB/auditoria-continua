import type {
  AuditExecution,
  AuditExecutionDetail,
  AuditProject,
  AuditTestDefinition,
  DataSource,
  FileProfile,
  Finding,
  FindingEvidence,
  HealthStatus,
  ProjectMappings,
  UploadedFile,
} from "@/features/audit-workbench/domain/types";
import type {
  AuditReport,
  FileQualityReport,
  ProjectQualityReport,
  TestConfiguration,
  TestConfigurationInput,
  TestReadiness,
} from "@/features/audit-wizard/domain/types";

const apiUrl = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

/** El backend responde `{"detail": "..."}`; se extrae para mostrar la causa real. */
async function readErrorMessage(response: Response): Promise<string> {
  const raw = (await response.text()) || response.statusText;
  try {
    const parsed = JSON.parse(raw) as { detail?: unknown };
    if (typeof parsed.detail === "string") {
      return parsed.detail;
    }
    if (Array.isArray(parsed.detail)) {
      return parsed.detail
        .map((item) => (item as { msg?: string }).msg ?? JSON.stringify(item))
        .join(" · ");
    }
  } catch {
    // La respuesta no era JSON: se devuelve el texto tal cual.
  }
  return raw;
}

async function send(path: string, init?: RequestInit): Promise<Response> {
  const response = await fetch(`${apiUrl}${path}`, {
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(init?.headers ?? {}),
    },
    cache: "no-store",
  });

  if (!response.ok) {
    throw new Error(await readErrorMessage(response));
  }

  return response;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await send(path, init);
  return (await response.json()) as T;
}

export function apiFileUrl(path: string): string {
  return `${apiUrl}${path}`;
}

export const api = {
  health: () => request<HealthStatus>("/health"),
  listProjects: () => request<AuditProject[]>("/api/projects"),
  createProject: (payload: Record<string, unknown>) =>
    request<AuditProject>("/api/projects", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getProject: (projectId: string) => request<AuditProject>(`/api/projects/${projectId}`),
  listSources: (projectId: string) =>
    request<DataSource[]>(`/api/projects/${projectId}/sources`),
  createSource: (projectId: string, payload: Record<string, unknown>) =>
    request<DataSource>(`/api/projects/${projectId}/sources`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listFiles: (projectId: string) => request<UploadedFile[]>(`/api/projects/${projectId}/files`),
  uploadFile: async (projectId: string, dataSourceId: string, file: File) => {
    const formData = new FormData();
    formData.append("data_source_id", dataSourceId);
    formData.append("file", file);
    return request<UploadedFile>(`/api/projects/${projectId}/files`, {
      method: "POST",
      body: formData,
    });
  },
  getFileProfile: (fileId: string) => request<FileProfile>(`/api/files/${fileId}/profile`),
  listTests: () => request<AuditTestDefinition[]>("/api/tests"),
  getMappings: (projectId: string, testCode: string) =>
    request<ProjectMappings>(
      `/api/projects/${projectId}/mappings?test_code=${encodeURIComponent(testCode)}`,
    ),
  saveMappings: (projectId: string, payload: Record<string, unknown>) =>
    request<ProjectMappings>(`/api/projects/${projectId}/mappings`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  listExecutions: (projectId: string) =>
    request<AuditExecution[]>(`/api/projects/${projectId}/executions`),
  createExecution: (projectId: string, payload: Record<string, unknown>) =>
    request<AuditExecutionDetail>(`/api/projects/${projectId}/executions`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getExecution: (executionId: string) =>
    request<AuditExecutionDetail>(`/api/executions/${executionId}`),
  getExecutionFindings: (executionId: string) =>
    request<AuditExecutionDetail["findings"]>(`/api/executions/${executionId}/findings`),

  // Paso 3 — validación de calidad.
  getProjectQuality: (projectId: string) =>
    request<ProjectQualityReport>(`/api/projects/${projectId}/data-quality`),
  getFileQuality: (fileId: string) => request<FileQualityReport>(`/api/files/${fileId}/quality`),

  // Pasos 2 y 4 — definición y configuración de la prueba.
  listTestConfigurations: (projectId: string) =>
    request<TestConfiguration[]>(`/api/projects/${projectId}/test-configurations`),
  getTestConfiguration: (projectId: string, testCode: string) =>
    request<TestConfiguration>(
      `/api/projects/${projectId}/test-configurations/${encodeURIComponent(testCode)}`,
    ),
  saveTestConfiguration: (projectId: string, payload: TestConfigurationInput) =>
    request<TestConfiguration>(`/api/projects/${projectId}/test-configurations`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  getTestReadiness: (projectId: string, testCode: string) =>
    request<TestReadiness>(
      `/api/projects/${projectId}/test-configurations/${encodeURIComponent(testCode)}/readiness`,
    ),

  // Paso 6 — resultados.
  listProjectFindings: (projectId: string, filters: Record<string, string> = {}) => {
    const query = new URLSearchParams(filters).toString();
    return request<Finding[]>(
      `/api/projects/${projectId}/findings${query ? `?${query}` : ""}`,
    );
  },
  reviewFinding: (
    findingId: string,
    payload: { review_status?: string; classification?: string; reviewer_note?: string },
  ) =>
    request<Finding>(`/api/findings/${findingId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  listFindingEvidences: (findingId: string) =>
    request<FindingEvidence[]>(`/api/findings/${findingId}/evidences`),
  attachEvidence: (findingId: string, file: File, note: string) => {
    const formData = new FormData();
    formData.append("file", file);
    if (note.trim()) {
      formData.append("note", note.trim());
    }
    return request<FindingEvidence>(`/api/findings/${findingId}/evidences`, {
      method: "POST",
      body: formData,
    });
  },
  deleteEvidence: async (evidenceId: string) => {
    await send(`/api/evidences/${evidenceId}`, { method: "DELETE" });
  },
  generateReport: (executionId: string, payload: { title?: string; include_dismissed: boolean }) =>
    request<AuditReport>(`/api/executions/${executionId}/report`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listReports: (projectId: string) => request<AuditReport[]>(`/api/projects/${projectId}/reports`),
};

export function formatBytes(value: number | null | undefined): string {
  if (!value) {
    return "0 B";
  }
  const units = ["B", "KB", "MB", "GB"];
  let current = value;
  let index = 0;
  while (current >= 1024 && index < units.length - 1) {
    current /= 1024;
    index += 1;
  }
  return `${current.toFixed(index === 0 ? 0 : 1)} ${units[index]}`;
}

export function formatDate(value: string | null | undefined): string {
  if (!value) {
    return "Sin fecha";
  }
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString("es-CO");
}
