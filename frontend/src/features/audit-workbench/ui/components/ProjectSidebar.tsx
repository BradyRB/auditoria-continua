import type { AuditProject } from "@/features/audit-workbench/domain/types";

import styles from "./ProjectSidebar.module.css";

type ProjectSidebarProps = {
  projects: AuditProject[];
  selectedProjectId: string | null;
  onSelectProject: (projectId: string) => void;
};

export function ProjectSidebar({
  projects,
  selectedProjectId,
  onSelectProject,
}: ProjectSidebarProps) {
  return (
    <aside className={styles.sidebar}>
      <div className={styles.header}>
        <p className={styles.label}>Proyectos</p>
        <span className={styles.count}>{projects.length}</span>
      </div>
      <div className={styles.list}>
        {projects.length === 0 ? (
          <p className={styles.empty}>Crea el primer proyecto para iniciar la trazabilidad.</p>
        ) : null}
        {projects.map((project) => (
          <button
            key={project.id}
            className={`${styles.card} ${selectedProjectId === project.id ? styles.active : ""}`}
            onClick={() => onSelectProject(project.id)}
            type="button"
          >
            <span className={styles.name}>{project.name}</span>
            <span className={styles.meta}>{project.organization ?? "Sin organización"}</span>
            <span className={styles.status}>{project.status}</span>
          </button>
        ))}
      </div>
    </aside>
  );
}
