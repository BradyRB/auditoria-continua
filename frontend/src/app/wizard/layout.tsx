import { Suspense } from "react";

import { WizardShell } from "@/features/audit-wizard/ui/components/WizardShell";
import { WizardProvider } from "@/features/audit-wizard/state/WizardProvider";

import styles from "./layout.module.css";

export default function WizardLayout(props: LayoutProps<"/wizard">) {
  return (
    // El proveedor lee `useSearchParams`, que exige una frontera de Suspense.
    <Suspense fallback={<p className={styles.loading}>Cargando asistente…</p>}>
      <WizardProvider>
        <WizardShell>{props.children}</WizardShell>
      </WizardProvider>
    </Suspense>
  );
}
