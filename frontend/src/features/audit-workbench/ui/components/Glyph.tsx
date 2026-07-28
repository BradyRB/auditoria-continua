type GlyphName =
  | "logo"
  | "database"
  | "folder"
  | "play"
  | "status"
  | "document"
  | "upload"
  | "checklist"
  | "bug";

type GlyphProps = {
  name: GlyphName;
  size?: number;
  strokeWidth?: number;
};

export function Glyph({ name, size = 22, strokeWidth = 1.8 }: GlyphProps) {
  const commonProps = {
    fill: "none",
    height: size,
    stroke: "currentColor",
    strokeLinecap: "round" as const,
    strokeLinejoin: "round" as const,
    strokeWidth,
    viewBox: "0 0 24 24",
    width: size,
  };

  switch (name) {
    case "logo":
      return (
        <svg aria-hidden="true" fill="none" height={size} viewBox="0 0 36 36" width={size}>
          <path d="M6 4h6v28H6z" fill="currentColor" opacity="0.18" />
          <path d="M15 6h6v9l9-9h6L24 18l12 12h-7l-8-8v8h-6V6Z" fill="currentColor" />
        </svg>
      );
    case "database":
      return (
        <svg {...commonProps}>
          <ellipse cx="12" cy="5.5" rx="7" ry="3.5" />
          <path d="M5 5.5v13c0 1.93 3.13 3.5 7 3.5s7-1.57 7-3.5v-13" />
          <path d="M5 12.5c0 1.93 3.13 3.5 7 3.5s7-1.57 7-3.5" />
        </svg>
      );
    case "folder":
      return (
        <svg {...commonProps}>
          <path d="M3 7.5A2.5 2.5 0 0 1 5.5 5H10l2 2h6.5A2.5 2.5 0 0 1 21 9.5v8A2.5 2.5 0 0 1 18.5 20h-13A2.5 2.5 0 0 1 3 17.5v-10Z" />
        </svg>
      );
    case "play":
      return (
        <svg {...commonProps}>
          <circle cx="12" cy="12" r="9" />
          <path d="m10 8 6 4-6 4V8Z" fill="currentColor" stroke="none" />
        </svg>
      );
    case "status":
      return (
        <svg {...commonProps}>
          <circle cx="12" cy="12" r="8.5" />
          <path d="M12 12h.01" />
        </svg>
      );
    case "document":
      return (
        <svg {...commonProps}>
          <path d="M7 3.5h7l4 4v13A1.5 1.5 0 0 1 16.5 22h-9A1.5 1.5 0 0 1 6 20.5v-15A2 2 0 0 1 8 3.5Z" />
          <path d="M14 3.5v4h4" />
          <path d="M9 13h6M9 17h6M9 9h2" />
        </svg>
      );
    case "upload":
      return (
        <svg {...commonProps}>
          <path d="M12 15V5" />
          <path d="m8.5 8.5 3.5-3.5 3.5 3.5" />
          <path d="M5 16.5A3.5 3.5 0 1 0 6.5 23h10a3.5 3.5 0 0 0 .63-6.94A5.5 5.5 0 0 0 6.7 13.2 4 4 0 0 0 5 16.5Z" />
        </svg>
      );
    case "checklist":
      return (
        <svg {...commonProps}>
          <path d="M8 6h10M8 12h10M8 18h10" />
          <path d="m4.5 6 .8.8L6.8 5M4.5 12l.8.8L6.8 11M4.5 18l.8.8L6.8 17" />
        </svg>
      );
    case "bug":
      return (
        <svg {...commonProps}>
          <path d="M12 8a4 4 0 0 1 4 4v3a4 4 0 0 1-8 0v-3a4 4 0 0 1 4-4Z" />
          <path d="M9.5 8.5V7a2.5 2.5 0 1 1 5 0v1.5" />
          <path d="M4 13h4M16 13h4M5.5 8.5l2 1M18.5 8.5l-2 1M5.5 17.5l2-1M18.5 17.5l-2-1" />
        </svg>
      );
    default:
      return null;
  }
}
