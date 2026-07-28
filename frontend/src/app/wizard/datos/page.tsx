import type { Metadata } from "next";

import { DataStep } from "@/features/audit-wizard/ui/steps/DataStep";

export const metadata: Metadata = {
  title: "Paso 3 · Datos",
};

export default function WizardDataPage() {
  return <DataStep />;
}
