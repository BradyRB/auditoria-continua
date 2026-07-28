"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { WIZARD_STEPS } from "@/features/audit-wizard/domain/steps";
import type { WizardStepId } from "@/features/audit-wizard/domain/types";
import { useWizard } from "@/features/audit-wizard/state/WizardContext";

import { StatusMessage } from "./StatusMessage";
import { WizardStepper } from "./WizardStepper";
import styles from "./WizardShell.module.css";

type WizardShellProps = {
  children: React.ReactNode;
};

export function WizardShell({ children }: WizardShellProps) {
  const pathname = usePathname();
  const { projectId, testCode, project, configuration, mappings, readiness, error, setError } =
    useWizard();

  const currentStep: WizardStepId =
    WIZARD_STEPS.find((step) => pathname.startsWith(step.path))?.id ?? "proyecto";

  // Un paso se considera cumplido cuando su resultado existe en el backend,
  // no cuando el usuario simplemente lo visitó.
  const completedSteps: WizardStepId[] = [];
  if (projectId) {
    completedSteps.push("proyecto");
  }
  if (configuration?.objective && configuration.scope && configuration.exception_criteria) {
    completedSteps.push("prueba");
  }
  if (mappings?.is_complete) {
    completedSteps.push("datos");
  }
  if (configuration?.confirmed_ready) {
    completedSteps.push("configuracion");
  }
  if (configuration?.status === "executed") {
    completedSteps.push("ejecucion");
  }

  const reachableSteps: WizardStepId[] = ["proyecto"];
  if (projectId) {
    reachableSteps.push("prueba");
  }
  if (projectId && testCode) {
    reachableSteps.push("datos", "configuracion");
  }
  if (readiness?.is_ready) {
    reachableSteps.push("ejecucion");
  }

  const buildHref = (path: string) => {
    const params = new URLSearchParams();
    if (projectId) {
      params.set("project", projectId);
    }
    if (testCode) {
      params.set("test", testCode);
    }
    const query = params.toString();
    return query ? `${path}?${query}` : path;
  };

  const resultsHref = projectId ? `/resultados?project=${projectId}` : "/resultados";

  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <div className={styles.headerTop}>
          <div>
            <p className={styles.eyebrow}>Asistente de auditoría continua</p>
            <h1 className={styles.title}>
              {project ? project.name : "Configurar una prueba de auditoría"}
            </h1>
            <p className={styles.subtitle}>
              {project
                ? `${project.organization ?? "Sin organización"} · prueba ${testCode ?? "por definir"}`
                : "Cinco pasos para dejar una prueba lista y ejecutada."}
            </p>
          </div>

          <div className={styles.headerActions}>
            <Link className={styles.linkGhost} href="/">
              Dashboard
            </Link>
            <Link className={styles.linkGhost} href={resultsHref}>
              Resultados
            </Link>
          </div>
        </div>

        <WizardStepper
          buildHref={buildHref}
          completedSteps={completedSteps}
          currentStep={currentStep}
          reachableSteps={reachableSteps}
        />
      </header>

      {error ? (
        <div className={styles.errorSlot}>
          <StatusMessage title="No se pudo completar la operación" tone="danger">
            <p>{error}</p>
            <button className={styles.dismiss} onClick={() => setError(null)} type="button">
              Descartar
            </button>
          </StatusMessage>
        </div>
      ) : null}

      <main className={styles.content}>{children}</main>
    </div>
  );
}
