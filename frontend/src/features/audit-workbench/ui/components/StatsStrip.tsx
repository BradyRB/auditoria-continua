import { Glyph } from "./Glyph";
import styles from "./StatsStrip.module.css";

type StatsStripProps = {
  sourcesCount: number;
  filesCount: number;
  executionsCount: number;
  backendConnected: boolean;
};

export function StatsStrip({
  sourcesCount,
  filesCount,
  executionsCount,
  backendConnected,
}: StatsStripProps) {
  const items = [
    {
      icon: "database" as const,
      label: "Fuentes",
      value: String(sourcesCount),
      tone: "teal",
    },
    {
      icon: "folder" as const,
      label: "Archivos",
      value: String(filesCount),
      tone: "teal",
    },
    {
      icon: "play" as const,
      label: "Ejecuciones",
      value: String(executionsCount),
      tone: "teal",
    },
    {
      icon: "status" as const,
      label: backendConnected ? "Backend conectado" : "Backend no disponible",
      value: "Estado del sistema",
      tone: backendConnected ? "green" : "red",
      compact: true,
    },
  ];

  return (
    <div className={styles.strip}>
      {items.map((item) => (
        <article key={item.label} className={`${styles.card} ${styles[item.tone]}`}>
          <div className={styles.iconWrap}>
            <Glyph name={item.icon} size={24} />
          </div>
          <div>
            <p className={`${styles.label} ${item.compact ? styles.labelStrong : ""}`}>{item.label}</p>
            <p className={styles.value}>{item.value}</p>
          </div>
        </article>
      ))}
    </div>
  );
}
