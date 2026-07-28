import styles from "./StepPanel.module.css";

type StepPanelProps = {
  title: string;
  description?: string;
  aside?: React.ReactNode;
  children: React.ReactNode;
};

export function StepPanel({ title, description, aside, children }: StepPanelProps) {
  return (
    <section className={styles.panel}>
      <header className={styles.header}>
        <div>
          <h2 className={styles.title}>{title}</h2>
          {description ? <p className={styles.description}>{description}</p> : null}
        </div>
        {aside ? <div className={styles.aside}>{aside}</div> : null}
      </header>
      <div className={styles.body}>{children}</div>
    </section>
  );
}
