import type { FindingClassification } from "@/features/audit-workbench/domain/types";

export const CLASSIFICATION_LABELS: Record<FindingClassification, string> = {
  confirmed_exception: "Excepción confirmada",
  false_positive: "Falso positivo",
  needs_more_information: "Requiere más información",
  not_applicable: "No aplica",
};

export const CLASSIFICATION_OPTIONS = Object.keys(
  CLASSIFICATION_LABELS,
) as FindingClassification[];

/** Clasificaciones que excluyen el hallazgo del informe por defecto. */
export const DISMISSED_CLASSIFICATIONS: FindingClassification[] = [
  "false_positive",
  "not_applicable",
];

export const REVIEW_STATUS_LABELS: Record<string, string> = {
  pending_review: "Pendiente de revisión",
  in_review: "En revisión",
  classified: "Clasificado",
  closed: "Cerrado",
};

export const SEVERITY_LABELS: Record<string, string> = {
  critical: "Crítica",
  critica: "Crítica",
  high: "Alta",
  alta: "Alta",
  medium: "Media",
  media: "Media",
  low: "Baja",
  baja: "Baja",
};

export function severityLabel(value: string): string {
  return SEVERITY_LABELS[value.toLowerCase()] ?? value;
}
