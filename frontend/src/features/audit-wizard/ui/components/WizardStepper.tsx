"use client";

import Link from "next/link";

import { WIZARD_STEPS } from "@/features/audit-wizard/domain/steps";
import type { WizardStepId } from "@/features/audit-wizard/domain/types";

import styles from "./WizardStepper.module.css";

type WizardStepperProps = {
  currentStep: WizardStepId;
  /** Pasos alcanzables según lo que el usuario ya completó. */
  reachableSteps: WizardStepId[];
  /** Pasos cuyos requisitos ya están satisfechos. */
  completedSteps: WizardStepId[];
  buildHref: (path: string) => string;
};

export function WizardStepper({
  currentStep,
  reachableSteps,
  completedSteps,
  buildHref,
}: WizardStepperProps) {
  const currentOrder = WIZARD_STEPS.find((item) => item.id === currentStep)?.order ?? 1;

  return (
    <nav aria-label="Progreso del asistente" className={styles.stepper}>
      <ol className={styles.list}>
        {WIZARD_STEPS.map((step) => {
          const isCurrent = step.id === currentStep;
          const isCompleted = completedSteps.includes(step.id) && !isCurrent;
          const isReachable = reachableSteps.includes(step.id);

          const stateClass = isCurrent
            ? styles.itemCurrent
            : isCompleted
              ? styles.itemCompleted
              : isReachable
                ? styles.itemReachable
                : styles.itemLocked;

          const content = (
            <>
              <span aria-hidden="true" className={styles.marker}>
                {isCompleted ? "✓" : step.order}
              </span>
              <span className={styles.body}>
                <span className={styles.label}>{step.label}</span>
                <span className={styles.description}>{step.description}</span>
              </span>
            </>
          );

          return (
            <li className={`${styles.item} ${stateClass}`} key={step.id}>
              {isReachable && !isCurrent ? (
                <Link className={styles.trigger} href={buildHref(step.path)}>
                  {content}
                </Link>
              ) : (
                <span
                  aria-current={isCurrent ? "step" : undefined}
                  aria-disabled={!isReachable}
                  className={styles.trigger}
                >
                  {content}
                </span>
              )}
              {step.order < WIZARD_STEPS.length ? (
                <span
                  aria-hidden="true"
                  className={`${styles.connector} ${
                    step.order < currentOrder ? styles.connectorDone : ""
                  }`}
                />
              ) : null}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
