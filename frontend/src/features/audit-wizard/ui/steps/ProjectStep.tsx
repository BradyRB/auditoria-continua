"use client";

import { useState } from "react";

import { StatusMessage } from "@/features/audit-wizard/ui/components/StatusMessage";
import { StepPanel } from "@/features/audit-wizard/ui/components/StepPanel";
import { WizardNav } from "@/features/audit-wizard/ui/components/WizardNav";
import { useWizard } from "@/features/audit-wizard/state/WizardContext";
import { api, formatDate } from "@/lib/api";

import styles from "./ProjectStep.module.css";

type DraftProject = {
  name: string;
  organization: string;
  description: string;
  period_start: string;
  period_end: string;
};

const EMPTY_DRAFT: DraftProject = {
  name: "",
  organization: "",
  description: "",
  period_start: "",
  period_end: "",
};

export function ProjectStep() {
  const { projects, projectId, selectProject, goToStep, refresh, setError, isLoading } = useWizard();
  const [mode, setMode] = useState<"select" | "create">("select");
  const [draft, setDraft] = useState<DraftProject>(EMPTY_DRAFT);
  const [isSaving, setIsSaving] = useState(false);

  const isDraftValid = draft.name.trim().length > 0;

  const handleCreate = async () => {
    if (!isDraftValid) {
      return;
    }
    setIsSaving(true);
    setError(null);
    try {
      const created = await api.createProject({
        name: draft.name.trim(),
        organization: draft.organization.trim() || null,
        description: draft.description.trim() || null,
        period_start: draft.period_start || null,
        period_end: draft.period_end || null,
      });
      setDraft(EMPTY_DRAFT);
      setMode("select");
      await refresh();
      selectProject(created.id);
    } catch (createError) {
      setError(
        createError instanceof Error ? createError.message : "No se pudo crear el proyecto.",
      );
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <StepPanel
      description={
        mode === "create"
          ? "Define el proyecto que agrupará las fuentes, pruebas, ejecuciones y hallazgos."
          : "Todo el trabajo del asistente queda asociado a un proyecto: sus fuentes, pruebas, ejecuciones y hallazgos."
      }
      title="Paso 1 · Proyecto"
    >
      {mode === "create" ? (
        <form
          className={styles.form}
          onSubmit={(event) => {
            event.preventDefault();
            void handleCreate();
          }}
        >
          <label className={styles.field}>
            <span className={styles.label}>Nombre del proyecto</span>
            <input
              className={styles.input}
              onChange={(event) => setDraft({ ...draft, name: event.target.value })}
              placeholder="Auditoría continua 2026-S1"
              required
              value={draft.name}
            />
          </label>

          <label className={styles.field}>
            <span className={styles.label}>Organización</span>
            <input
              className={styles.input}
              onChange={(event) => setDraft({ ...draft, organization: event.target.value })}
              placeholder="Cooperativa de Ahorro y Crédito"
              value={draft.organization}
            />
          </label>

          <label className={styles.fieldWide}>
            <span className={styles.label}>Descripción</span>
            <textarea
              className={styles.textarea}
              onChange={(event) => setDraft({ ...draft, description: event.target.value })}
              placeholder="Contexto del encargo y equipo responsable."
              rows={3}
              value={draft.description}
            />
          </label>

          <label className={styles.field}>
            <span className={styles.label}>Inicio del período</span>
            <input
              className={styles.input}
              onChange={(event) => setDraft({ ...draft, period_start: event.target.value })}
              type="date"
              value={draft.period_start}
            />
          </label>

          <label className={styles.field}>
            <span className={styles.label}>Fin del período</span>
            <input
              className={styles.input}
              onChange={(event) => setDraft({ ...draft, period_end: event.target.value })}
              type="date"
              value={draft.period_end}
            />
          </label>

          {/* El envío vive en la barra única del paso; este botón sólo permite
              confirmar con Enter desde cualquier campo del formulario. */}
          <button className={styles.hiddenSubmit} tabIndex={-1} type="submit">
            Crear proyecto
          </button>
        </form>
      ) : (
        <div className={styles.list}>
          {isLoading && projects.length === 0 ? (
            <StatusMessage tone="info">Cargando proyectos…</StatusMessage>
          ) : null}

          {!isLoading && projects.length === 0 ? (
            <StatusMessage title="Todavía no hay proyectos" tone="info">
              Crea el primero para comenzar el asistente.
            </StatusMessage>
          ) : null}

          {projects.map((item) => {
            const isSelected = item.id === projectId;
            return (
              <button
                aria-pressed={isSelected}
                className={`${styles.card} ${isSelected ? styles.cardSelected : ""}`}
                key={item.id}
                onClick={() => selectProject(item.id)}
                type="button"
              >
                <span className={styles.cardMain}>
                  <span className={styles.cardTitle}>{item.name}</span>
                  <span className={styles.cardMeta}>
                    {item.organization ?? "Sin organización"} · creado {formatDate(item.created_at)}
                  </span>
                  {item.description ? (
                    <span className={styles.cardDescription}>{item.description}</span>
                  ) : null}
                </span>
                <span className={styles.cardState}>{isSelected ? "Seleccionado" : "Elegir"}</span>
              </button>
            );
          })}
        </div>
      )}

      {mode === "create" ? (
        <WizardNav
          blockedReason={isDraftValid ? null : "Escribe al menos el nombre del proyecto."}
          isBusy={isSaving}
          nextLabel="Crear proyecto y continuar"
          onBack={() => setMode("select")}
          backLabel="Cancelar"
          onNext={() => void handleCreate()}
        />
      ) : (
        <WizardNav
          blockedReason={projectId ? null : "Selecciona o crea un proyecto para continuar."}
          nextLabel="Continuar a Prueba"
          onNext={() => goToStep("prueba")}
          onSecondary={() => setMode("create")}
          secondaryLabel="Crear proyecto nuevo"
        />
      )}
    </StepPanel>
  );
}
