"use client";

import { createContext, useContext } from "react";

import type {
  AuditProject,
  AuditTestDefinition,
  DataSource,
  ProjectMappings,
  UploadedFile,
} from "@/features/audit-workbench/domain/types";
import type {
  ProjectQualityReport,
  TestConfiguration,
  TestReadiness,
  WizardStepId,
} from "@/features/audit-wizard/domain/types";

/**
 * Estado compartido por los cinco pasos del asistente.
 *
 * El proyecto y la prueba viven en la URL para que cada paso sea recargable y
 * enlazable; el resto se deriva del backend, que es la única fuente de verdad.
 */
export type WizardContextValue = {
  projectId: string | null;
  testCode: string | null;
  project: AuditProject | null;
  projects: AuditProject[];
  sources: DataSource[];
  files: UploadedFile[];
  catalog: AuditTestDefinition[];
  configuration: TestConfiguration | null;
  quality: ProjectQualityReport | null;
  mappings: ProjectMappings | null;
  readiness: TestReadiness | null;
  isLoading: boolean;
  error: string | null;
  selectProject: (projectId: string) => void;
  selectTest: (testCode: string) => void;
  goToStep: (step: WizardStepId) => void;
  refresh: () => Promise<void>;
  setError: (message: string | null) => void;
};

const WizardContext = createContext<WizardContextValue | null>(null);

export const WizardContextProvider = WizardContext.Provider;

export function useWizard(): WizardContextValue {
  const value = useContext(WizardContext);
  if (value === null) {
    throw new Error("useWizard must be used inside the wizard layout.");
  }
  return value;
}
