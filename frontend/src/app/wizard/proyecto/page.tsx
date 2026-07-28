import type { Metadata } from "next";

import { ProjectStep } from "@/features/audit-wizard/ui/steps/ProjectStep";

export const metadata: Metadata = {
  title: "Paso 1 · Proyecto",
};

export default function WizardProjectPage() {
  return <ProjectStep />;
}
