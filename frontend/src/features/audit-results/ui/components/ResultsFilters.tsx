"use client";

import type { AuditExecution } from "@/features/audit-workbench/domain/types";
import {
  CLASSIFICATION_LABELS,
  CLASSIFICATION_OPTIONS,
  REVIEW_STATUS_LABELS,
} from "@/features/audit-results/domain/classification";
import { formatDate } from "@/lib/api";

import styles from "./ResultsFilters.module.css";

export type ResultsFilterState = {
  executionId: string;
  reviewStatus: string;
  classification: string;
};

type ResultsFiltersProps = {
  executions: AuditExecution[];
  value: ResultsFilterState;
  onChange: (value: ResultsFilterState) => void;
};

export function ResultsFilters({ executions, value, onChange }: ResultsFiltersProps) {
  return (
    <div className={styles.filters}>
      <label className={styles.field}>
        <span className={styles.label}>Ejecución</span>
        <select
          className={styles.select}
          onChange={(event) => onChange({ ...value, executionId: event.target.value })}
          value={value.executionId}
        >
          <option value="">Todas las ejecuciones</option>
          {executions.map((execution) => (
            <option key={execution.id} value={execution.id}>
              {execution.test_code} · {formatDate(execution.started_at)} ·{" "}
              {execution.exceptions_found ?? 0} excepción(es)
            </option>
          ))}
        </select>
      </label>

      <label className={styles.field}>
        <span className={styles.label}>Estado de revisión</span>
        <select
          className={styles.select}
          onChange={(event) => onChange({ ...value, reviewStatus: event.target.value })}
          value={value.reviewStatus}
        >
          <option value="">Todos</option>
          {Object.entries(REVIEW_STATUS_LABELS).map(([key, label]) => (
            <option key={key} value={key}>
              {label}
            </option>
          ))}
        </select>
      </label>

      <label className={styles.field}>
        <span className={styles.label}>Clasificación</span>
        <select
          className={styles.select}
          onChange={(event) => onChange({ ...value, classification: event.target.value })}
          value={value.classification}
        >
          <option value="">Todas</option>
          {CLASSIFICATION_OPTIONS.map((option) => (
            <option key={option} value={option}>
              {CLASSIFICATION_LABELS[option]}
            </option>
          ))}
        </select>
      </label>
    </div>
  );
}
