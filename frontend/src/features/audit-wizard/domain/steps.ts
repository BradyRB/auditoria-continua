import type { Periodicity, WizardStep, WizardStepId } from "./types";

export const WIZARD_STEPS: WizardStep[] = [
  {
    id: "proyecto",
    order: 1,
    label: "Proyecto",
    description: "Crear o seleccionar el proyecto de auditoría.",
    path: "/wizard/proyecto",
  },
  {
    id: "prueba",
    order: 2,
    label: "Prueba",
    description: "Definir la prueba, su objetivo, alcance y criterio de excepción.",
    path: "/wizard/prueba",
  },
  {
    id: "datos",
    order: 3,
    label: "Datos",
    description: "Cargar archivos, validar su calidad y mapear columnas.",
    path: "/wizard/datos",
  },
  {
    id: "configuracion",
    order: 4,
    label: "Configuración",
    description: "Definir parámetros, periodicidad y confirmar que la prueba está lista.",
    path: "/wizard/configuracion",
  },
  {
    id: "ejecucion",
    order: 5,
    label: "Ejecución",
    description: "Revisar el resumen y ejecutar la prueba.",
    path: "/wizard/ejecucion",
  },
];

export function getStep(id: WizardStepId): WizardStep {
  const step = WIZARD_STEPS.find((item) => item.id === id);
  if (!step) {
    throw new Error(`Unknown wizard step: ${id}`);
  }
  return step;
}

export const PERIODICITY_LABELS: Record<Periodicity, string> = {
  on_demand: "Bajo demanda",
  daily: "Diaria",
  weekly: "Semanal",
  monthly: "Mensual",
  quarterly: "Trimestral",
  semiannual: "Semestral",
  annual: "Anual",
};

export const PERIODICITY_OPTIONS = Object.keys(PERIODICITY_LABELS) as Periodicity[];
