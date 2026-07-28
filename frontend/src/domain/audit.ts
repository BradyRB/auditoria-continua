export type HealthStatus = {
  status: string;
};

export type DataSource = {
  id: string;
  project_id: string;
  name: string;
  source_type: string;
  description: string | null;
  created_at: string;
};

export type ColumnProfile = {
  id: string;
  uploaded_file_id: string;
  column_name: string;
  detected_type: string;
  null_count: number;
  null_percentage: number;
  distinct_count: number;
  duplicate_count: number;
  minimum_value: string | null;
  maximum_value: string | null;
  sample_values: string[];
};

export type UploadedFile = {
  id: string;
  project_id: string;
  data_source_id: string | null;
  original_name: string;
  stored_name: string;
  original_path: string;
  normalized_path: string | null;
  extension: string;
  mime_type: string | null;
  size_bytes: number;
  sha256: string;
  row_count: number | null;
  column_count: number | null;
  processing_status: string;
  created_at: string;
  data_source?: DataSource | null;
  column_profiles?: ColumnProfile[];
};

export type FileProfile = {
  file: UploadedFile;
  columns: ColumnProfile[];
};

export type AuditProject = {
  id: string;
  name: string;
  organization: string | null;
  description: string | null;
  period_start: string | null;
  period_end: string | null;
  status: string;
  created_at: string;
  updated_at: string | null;
  data_sources?: DataSource[];
  uploaded_files?: UploadedFile[];
};

export type AuditTestDefinition = {
  id: string;
  code: string;
  name: string;
  category: string;
  description: string;
  objective: string;
  required_sources: string[];
  required_fields: string[];
  default_severity: string;
  enabled: boolean;
};

export type FieldMapping = {
  id?: string;
  project_id?: string;
  test_code?: string;
  uploaded_file_id: string;
  canonical_field: string;
  source_column: string;
  transformation: string | null;
  confirmed: boolean;
  created_at?: string;
};

export type MappingProposal = {
  canonical_field: string;
  uploaded_file_id: string | null;
  source_column: string | null;
  confidence: string;
  reason: string | null;
};

export type ProjectMappings = {
  project_id: string;
  test_code: string;
  required_fields: string[];
  missing_fields: string[];
  is_complete: boolean;
  mappings: FieldMapping[];
  proposals: MappingProposal[];
};

export type AuditExecution = {
  id: string;
  project_id: string;
  test_code: string;
  status: string;
  parameters: Record<string, unknown>;
  started_at: string | null;
  completed_at: string | null;
  records_analyzed: number | null;
  exceptions_found: number | null;
  error_message: string | null;
};

export type FindingEvidence = {
  id: string;
  finding_id: string;
  original_name: string;
  mime_type: string | null;
  size_bytes: number;
  sha256: string;
  note: string | null;
  created_at: string;
};

export type FindingClassification =
  | "confirmed_exception"
  | "false_positive"
  | "needs_more_information"
  | "not_applicable";

export type Finding = {
  id: string;
  execution_id: string;
  project_id: string;
  test_code: string;
  record_key: string;
  title: string;
  reason: string;
  observed_value: string | null;
  expected_value: string | null;
  severity: string;
  confidence: string;
  source_file_ids: string[];
  evidence: Record<string, unknown>;
  review_status: string;
  classification: FindingClassification | null;
  reviewer_note: string | null;
  reviewed_at: string | null;
  evidences: FindingEvidence[];
  created_at: string;
};

export type AuditExecutionDetail = AuditExecution & {
  findings: Finding[];
};
