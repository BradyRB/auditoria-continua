"use client";

import { useState } from "react";

import type { Finding, FindingClassification } from "@/features/audit-workbench/domain/types";
import {
  CLASSIFICATION_LABELS,
  CLASSIFICATION_OPTIONS,
  REVIEW_STATUS_LABELS,
  severityLabel,
} from "@/features/audit-results/domain/classification";
import { formatBytes, formatDate } from "@/lib/api";

import { EvidenceList } from "./EvidenceList";
import styles from "./FindingCard.module.css";

type FindingCardProps = {
  finding: Finding;
  onClassify: (
    findingId: string,
    classification: FindingClassification,
    note: string,
  ) => Promise<void>;
  onAttachEvidence: (findingId: string, file: File, note: string) => Promise<void>;
  onDeleteEvidence: (evidenceId: string) => Promise<void>;
};

export function FindingCard({
  finding,
  onClassify,
  onAttachEvidence,
  onDeleteEvidence,
}: FindingCardProps) {
  const [note, setNote] = useState(finding.reviewer_note ?? "");
  const [isExpanded, setIsExpanded] = useState(false);
  const [pendingClassification, setPendingClassification] = useState<string | null>(null);

  const handleClassify = async (classification: FindingClassification) => {
    setPendingClassification(classification);
    try {
      await onClassify(finding.id, classification, note);
    } finally {
      setPendingClassification(null);
    }
  };

  const evidenceKeys = Object.entries(finding.evidence).filter(
    ([key]) => key !== "executed_sql",
  );

  return (
    <article className={styles.card}>
      <header className={styles.header}>
        <div className={styles.headerMain}>
          <div className={styles.badges}>
            <span className={styles.testCode}>{finding.test_code}</span>
            <span className={`${styles.severity} ${styles[`severity_${finding.severity}`] ?? ""}`}>
              {severityLabel(finding.severity)}
            </span>
            <span className={styles.status}>
              {REVIEW_STATUS_LABELS[finding.review_status] ?? finding.review_status}
            </span>
            {finding.classification ? (
              <span className={styles.classification}>
                {CLASSIFICATION_LABELS[finding.classification]}
              </span>
            ) : null}
          </div>
          <h3 className={styles.title}>{finding.title}</h3>
          <p className={styles.recordKey}>
            Registro: <code>{finding.record_key}</code>
          </p>
        </div>

        <button
          aria-expanded={isExpanded}
          className={styles.toggle}
          onClick={() => setIsExpanded((current) => !current)}
          type="button"
        >
          {isExpanded ? "Ocultar detalle" : "Ver detalle"}
        </button>
      </header>

      <p className={styles.reason}>{finding.reason}</p>

      <div className={styles.values}>
        <div>
          <span className={styles.valueLabel}>Observado</span>
          <span className={styles.valueText}>{finding.observed_value ?? "No disponible"}</span>
        </div>
        <div>
          <span className={styles.valueLabel}>Esperado</span>
          <span className={styles.valueText}>{finding.expected_value ?? "No disponible"}</span>
        </div>
        <div>
          <span className={styles.valueLabel}>Confianza</span>
          <span className={styles.valueText}>{finding.confidence}</span>
        </div>
      </div>

      {isExpanded ? (
        <div className={styles.detail}>
          <h4 className={styles.detailTitle}>Evidencia del motor</h4>
          <dl className={styles.evidenceGrid}>
            {evidenceKeys.map(([key, value]) => (
              <div className={styles.evidenceRow} key={key}>
                <dt>{key}</dt>
                <dd>{String(value)}</dd>
              </div>
            ))}
          </dl>
          {typeof finding.evidence.executed_sql === "string" ? (
            <details className={styles.sql}>
              <summary>SQL ejecutado</summary>
              <pre>{finding.evidence.executed_sql}</pre>
            </details>
          ) : null}
        </div>
      ) : null}

      <div className={styles.review}>
        <label className={styles.noteField}>
          <span className={styles.valueLabel}>Nota del revisor</span>
          <textarea
            className={styles.noteInput}
            onChange={(event) => setNote(event.target.value)}
            placeholder="Justifica la clasificación y deja constancia de lo verificado."
            rows={2}
            value={note}
          />
        </label>

        <div className={styles.classificationRow}>
          {CLASSIFICATION_OPTIONS.map((option) => (
            <button
              className={`${styles.classifyButton} ${
                finding.classification === option ? styles.classifyButtonActive : ""
              }`}
              disabled={pendingClassification !== null}
              key={option}
              onClick={() => void handleClassify(option)}
              type="button"
            >
              {CLASSIFICATION_LABELS[option]}
            </button>
          ))}
        </div>

        {finding.reviewed_at ? (
          <p className={styles.reviewedAt}>Última revisión: {formatDate(finding.reviewed_at)}</p>
        ) : null}
      </div>

      <EvidenceList
        evidences={finding.evidences}
        formatSize={formatBytes}
        onAttach={(file, evidenceNote) => onAttachEvidence(finding.id, file, evidenceNote)}
        onDelete={onDeleteEvidence}
      />
    </article>
  );
}
