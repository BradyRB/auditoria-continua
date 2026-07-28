import styles from "./StatusMessage.module.css";

type StatusMessageProps = {
  tone: "info" | "success" | "warning" | "danger";
  title?: string;
  children: React.ReactNode;
};

const TONE_CLASS: Record<StatusMessageProps["tone"], string> = {
  info: styles.info,
  success: styles.success,
  warning: styles.warning,
  danger: styles.danger,
};

export function StatusMessage({ tone, title, children }: StatusMessageProps) {
  return (
    <div className={`${styles.message} ${TONE_CLASS[tone]}`} role="status">
      {title ? <p className={styles.title}>{title}</p> : null}
      <div className={styles.body}>{children}</div>
    </div>
  );
}
