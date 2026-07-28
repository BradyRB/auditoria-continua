import type { Metadata } from "next";

import { TestStep } from "@/features/audit-wizard/ui/steps/TestStep";

export const metadata: Metadata = {
  title: "Paso 2 · Prueba",
};

export default function WizardTestPage() {
  return <TestStep />;
}
