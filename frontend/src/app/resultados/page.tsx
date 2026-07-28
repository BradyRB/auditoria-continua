import { Suspense } from "react";
import type { Metadata } from "next";

import { ResultsPage } from "@/features/audit-results/ui/pages/ResultsPage";

import styles from "./page.module.css";

export const metadata: Metadata = {
  title: "Resultados",
};

export default function ResultadosRoute() {
  return (
    // `useSearchParams` en la página exige una frontera de Suspense.
    <Suspense fallback={<p className={styles.loading}>Cargando resultados…</p>}>
      <ResultsPage />
    </Suspense>
  );
}
