"use client";

import { useRef, useState } from "react";

import type { FindingEvidence } from "@/features/audit-workbench/domain/types";
import { apiFileUrl } from "@/lib/api";

import styles from "./EvidenceList.module.css";

type EvidenceListProps = {
  evidences: FindingEvidence[];
  formatSize: (value: number) => string;
  onAttach: (file: File, note: string) => Promise<void>;
  onDelete: (evidenceId: string) => Promise<void>;
};

export function EvidenceList({ evidences, formatSize, onAttach, onDelete }: EvidenceListProps) {
  const [note, setNote] = useState("");
  const [isBusy, setIsBusy] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const handleAttach = async (file: File | undefined) => {
    if (!file) {
      return;
    }
    setIsBusy(true);
    try {
      await onAttach(file, note);
      setNote("");
    } finally {
      setIsBusy(false);
      if (inputRef.current) {
        inputRef.current.value = "";
      }
    }
  };

  return (
    <section className={styles.section}>
      <header className={styles.header}>
        <h4 className={styles.title}>Evidencias ({evidences.length})</h4>
      </header>

      {evidences.length > 0 ? (
        <ul className={styles.list}>
          {evidences.map((evidence) => (
            <li className={styles.item} key={evidence.id}>
              <div className={styles.itemMain}>
                <a
                  className={styles.link}
                  href={apiFileUrl(`/api/evidences/${evidence.id}/download`)}
                  rel="noreferrer"
                  target="_blank"
                >
                  {evidence.original_name}
                </a>
                <span className={styles.meta}>
                  {formatSize(evidence.size_bytes)} · SHA-256 {evidence.sha256.slice(0, 12)}…
                </span>
                {evidence.note ? <span className={styles.note}>{evidence.note}</span> : null}
              </div>
              <button
                className={styles.remove}
                disabled={isBusy}
                onClick={() => void onDelete(evidence.id)}
                type="button"
              >
                Eliminar
              </button>
            </li>
          ))}
        </ul>
      ) : (
        <p className={styles.empty}>Sin evidencias adjuntas para esta excepción.</p>
      )}

      <div className={styles.attachRow}>
        <input
          aria-label="Descripción de la evidencia"
          className={styles.noteInput}
          onChange={(event) => setNote(event.target.value)}
          placeholder="Descripción de la evidencia (opcional)"
          value={note}
        />
        <input
          aria-label="Adjuntar evidencia"
          className={styles.fileInput}
          disabled={isBusy}
          onChange={(event) => void handleAttach(event.target.files?.[0])}
          ref={inputRef}
          type="file"
        />
      </div>
    </section>
  );
}
