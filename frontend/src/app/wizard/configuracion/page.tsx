import type { Metadata } from "next";

import { ConfigurationStep } from "@/features/audit-wizard/ui/steps/ConfigurationStep";

export const metadata: Metadata = {
  title: "Paso 4 · Configuración",
};

export default function WizardConfigurationPage() {
  return <ConfigurationStep />;
}
