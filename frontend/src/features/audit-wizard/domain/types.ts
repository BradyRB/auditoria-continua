export type Periodicity =
  | "on_demand"
  | "daily"
  | "weekly"
  | "monthly"
  | "quarterly"
  | "semiannual"
  | "annual";

export type TestConfiguration = {
  id: string;
  project_id: string;
  test_code: string;
  objective: string | null;
  scope: string | null;
  exception_criteria: string | null;
  parameters: Record<string, unknown>;
  periodicity: Periodicity;
  next_run_on: string | null;
  status: "draft" | "configured" | "ready" | "executed";
  confirmed_ready: boolean;
  created_at: string;
  updated_at: string | null;
};

export type TestConfigurationInput = {
  test_code: string;
  objective: string | null;
  scope: string | null;
  exception_criteria: string | null;
  parameters: Record<string, unknown>;
  periodicity: Periodicity;
  next_run_on: string | null;
  confirmed_ready: boolean;
};

export type ReadinessCheck = {
  key: string;
  label: string;
  passed: boolean;
  blocking: boolean;
  detail: string;
};

export type TestReadiness = {
  project_id: string;
  test_code: string;
  is_ready: boolean;
  checks: ReadinessCheck[];
  missing_fields: string[];
  blocking_reasons: string[];
};

export type QualityVerdict = "passed" | "warning" | "blocked";

export type QualityIssue = {
  code: string;
  severity: "warning" | "blocking";
  column_name: string | null;
  message: string;
};

export type FileQualityReport = {
  uploaded_file_id: string;
  original_name: string;
  processing_status: string;
  row_count: number | null;
  column_count: number | null;
  verdict: QualityVerdict;
  score: number;
  issues: QualityIssue[];
};

export type ProjectQualityReport = {
  project_id: string;
  verdict: QualityVerdict;
  files_total: number;
  files_with_blocking_issues: number;
  files: FileQualityReport[];
};

export type AuditReport = {
  id: string;
  project_id: string;
  execution_id: string;
  test_code: string;
  title: string;
  summary: Record<string, unknown>;
  generated_at: string;
};

export type WizardStepId = "proyecto" | "prueba" | "datos" | "configuracion" | "ejecucion";

export type WizardStep = {
  id: WizardStepId;
  order: number;
  label: string;
  description: string;
  path: string;
};
