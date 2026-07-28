import styles from "./StatusBanner.module.css";

type StatusBannerProps = {
  healthStatus: "loading" | "connected" | "error";
  message: string;
};

export function StatusBanner({ healthStatus, message }: StatusBannerProps) {
  return (
    <section className={styles.banner}>
      <div>
        <p className={styles.eyebrow}>Kiriox</p>
        <h1 className={styles.title}>Flujo inicial de auditoría continua</h1>
      </div>
      <div className={`${styles.status} ${styles[healthStatus]}`}>
        <span className={styles.dot} />
        <span>{message}</span>
      </div>
    </section>
  );
}
