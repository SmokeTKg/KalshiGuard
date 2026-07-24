import type { ReactNode } from "react";

interface CardProps {
  children: ReactNode;
  eyebrow?: ReactNode;
  icon?: ReactNode;
  muted?: boolean;
  ariaLabelledBy?: string;
  as?: "section" | "article";
  className?: string;
}

export function Card({
  children,
  eyebrow,
  icon,
  muted,
  ariaLabelledBy,
  as = "section",
  className,
}: CardProps) {
  const Tag = as;
  const clases = ["card", muted ? "card--muted" : "", className ?? ""].filter(Boolean).join(" ");
  return (
    <Tag className={clases} aria-labelledby={ariaLabelledBy}>
      {eyebrow && (
        <p className="card__eyebrow" id={ariaLabelledBy}>
          {icon}
          {eyebrow}
        </p>
      )}
      {children}
    </Tag>
  );
}
