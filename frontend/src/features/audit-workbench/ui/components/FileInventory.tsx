import type { UploadedFile } from "@/features/audit-workbench/domain/types";
import { formatBytes, formatDate } from "@/lib/api";

import styles from "./FileInventory.module.css";

type FileInventoryProps = {
  files: UploadedFile[];
  selectedFileId: string | null;
  onSelectFile: (fileId: string) => void;
};

export function FileInventory({
  files,
  selectedFileId,
  onSelectFile,
}: FileInventoryProps) {
  return (
    <section className={styles.panel}>
      <div className={styles.header}>
        <h2 className={styles.title}>Inventario de archivos</h2>
        <span className={styles.count}>{files.length}</span>
      </div>
      <div className={styles.list}>
        {files.length === 0 ? <p className={styles.empty}>Aún no hay archivos procesados.</p> : null}
        {files.map((file) => (
          <button
            key={file.id}
            className={`${styles.card} ${selectedFileId === file.id ? styles.active : ""}`}
            onClick={() => onSelectFile(file.id)}
            type="button"
          >
            <strong>{file.original_name}</strong>
            <span>{file.data_source?.source_type ?? "Sin fuente"}</span>
            <span>
              {file.row_count ?? 0} filas · {file.column_count ?? 0} columnas
            </span>
            <span>{formatBytes(file.size_bytes)}</span>
            <span>{formatDate(file.created_at)}</span>
          </button>
        ))}
      </div>
    </section>
  );
}
