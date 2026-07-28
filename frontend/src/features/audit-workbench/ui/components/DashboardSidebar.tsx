"use client";

import { useMemo, useState } from "react";
import Link from "next/link";

import type { AuditProject } from "@/features/audit-workbench/domain/types";

import { ProjectForm } from "./ProjectForm";
import { Glyph } from "./Glyph";
import styles from "./DashboardSidebar.module.css";

type DashboardSidebarProps = {
  projects: AuditProject[];
  selectedProjectId: string | null;
  onSelectProject: (projectId: string) => void;
  onCreateProject: (value: {
    name: string;
    organization: string;
    description: string;
    period_start: string;
    period_end: string;
  }) => Promise<void>;
};

export function DashboardSidebar({
  projects,
  selectedProjectId,
  onSelectProject,
  onCreateProject,
}: DashboardSidebarProps) {
  const [isCreating, setIsCreating] = useState(false);
  const [query, setQuery] = useState("");

  const filteredProjects = useMemo(() => {
    const normalizedQuery = query.trim().toLowerCase();
    if (!normalizedQuery) {
      return projects;
    }
    return projects.filter((project) =>
      [project.name, project.organization ?? "", project.description ?? ""]
        .join(" ")
        .toLowerCase()
        .includes(normalizedQuery),
    );
  }, [projects, query]);

  return (
    <aside className={styles.sidebar}>
      <div className={styles.brand}>
        <div className={styles.logo}>
          <Glyph name="logo" size={42} />
        </div>
        <div>
          <p className={styles.brandName}>KIRIOX</p>
        </div>
      </div>

      <Link
        className={styles.wizardLink}
        href={selectedProjectId ? `/wizard/proyecto?project=${selectedProjectId}` : "/wizard/proyecto"}
      >
        <span className={styles.wizardIcon}>◇</span>
        <span>
          <span className={styles.wizardTitle}>Nueva prueba</span>
          <span className={styles.wizardSubtitle}>Asistente de 5 pasos</span>
        </span>
      </Link>

      <div className={styles.sectionHeader}>
        <h2>Proyectos</h2>
      </div>

      <button
        className={styles.createButton}
        onClick={() => setIsCreating((current) => !current)}
        type="button"
      >
        <span className={styles.plus}>+</span>
        <span>{isCreating ? "Cerrar creación" : "Crear proyecto"}</span>
      </button>

      {isCreating ? (
        <div className={styles.createPanel}>
          <ProjectForm
            onSubmit={async (value) => {
              await onCreateProject(value);
              setIsCreating(false);
            }}
          />
        </div>
      ) : null}

      <label className={styles.searchBox}>
        <input
          placeholder="Buscar proyectos..."
          value={query}
          onChange={(event) => setQuery(event.target.value)}
        />
        <span className={styles.searchIcon}>⌕</span>
      </label>

      <div className={styles.projectList}>
        {filteredProjects.map((project) => (
          <button
            key={project.id}
            className={`${styles.projectCard} ${
              selectedProjectId === project.id ? styles.projectCardActive : ""
            }`}
            onClick={() => onSelectProject(project.id)}
            type="button"
          >
            <div className={styles.projectAccent} />
            <div className={styles.projectBody}>
              <div className={styles.projectTitleRow}>
                <span className={styles.projectTitle}>{project.name}</span>
                <span className={styles.projectMenu}>⋮</span>
              </div>
              <div className={styles.projectMeta}>
                <span>{project.organization ?? "Sin organización"}</span>
                <span className={styles.dot} />
              </div>
            </div>
          </button>
        ))}
        {filteredProjects.length === 0 ? (
          <p className={styles.empty}>No hay proyectos para el filtro actual.</p>
        ) : null}
      </div>

      <button className={styles.linkButton} type="button">
        Ver todos los proyectos
        <span>›</span>
      </button>

      <nav className={styles.nav}>
        <button className={`${styles.navItem} ${styles.navItemActive}`} type="button">
          <span className={styles.navGlyph}>⌂</span>
          <span>Dashboard</span>
        </button>
        <button className={styles.navItem} type="button">
          <span className={styles.navGlyph}>⚙</span>
          <span>Configuración</span>
        </button>
        <button className={styles.navItem} type="button">
          <span className={styles.navGlyph}>👥</span>
          <span>Usuarios</span>
        </button>
        <button className={styles.navItem} type="button">
          <span className={styles.navGlyph}>?</span>
          <span>Ayuda</span>
        </button>
      </nav>
    </aside>
  );
}
