import type { Metadata } from "next";

import { ExecutionStep } from "@/features/audit-wizard/ui/steps/ExecutionStep";

export const metadata: Metadata = {
  title: "Paso 5 · Ejecución",
};

export default function WizardExecutionPage() {
  return <ExecutionStep />;
}
