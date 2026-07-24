/** Íconos SVG en línea, deliberadamente sin ninguna librería nueva (sección 41:
 * dependencias mínimas). Todos son decorativos (`aria-hidden`) — el texto
 * adyacente ya transmite el significado, así que no llevan `title` ni texto
 * propio que pudiera interferir con la auditoría de idioma (sección 47). */

import type { SVGProps } from "react";

function base(props: SVGProps<SVGSVGElement>) {
  return {
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 2,
    strokeLinecap: "round" as const,
    strokeLinejoin: "round" as const,
    "aria-hidden": true,
    ...props,
  };
}

export function IconTrendUp(props: SVGProps<SVGSVGElement>) {
  return (
    <svg {...base(props)}>
      <polyline points="3 17 9 11 13 15 21 6" />
      <polyline points="14 6 21 6 21 13" />
    </svg>
  );
}

export function IconTrendDown(props: SVGProps<SVGSVGElement>) {
  return (
    <svg {...base(props)}>
      <polyline points="3 7 9 13 13 9 21 18" />
      <polyline points="21 11 21 18 14 18" />
    </svg>
  );
}

export function IconBan(props: SVGProps<SVGSVGElement>) {
  return (
    <svg {...base(props)}>
      <circle cx="12" cy="12" r="9" />
      <line x1="5.5" y1="18.5" x2="18.5" y2="5.5" />
    </svg>
  );
}

export function IconAlertTriangle(props: SVGProps<SVGSVGElement>) {
  return (
    <svg {...base(props)}>
      <path d="M10.6 3.7 1.8 19a1.6 1.6 0 0 0 1.4 2.4h17.6a1.6 1.6 0 0 0 1.4-2.4L13.4 3.7a1.6 1.6 0 0 0-2.8 0Z" />
      <line x1="12" y1="9.5" x2="12" y2="13.5" />
      <line x1="12" y1="16.8" x2="12" y2="16.9" />
    </svg>
  );
}

export function IconSlashCircle(props: SVGProps<SVGSVGElement>) {
  return (
    <svg {...base(props)}>
      <circle cx="12" cy="12" r="9" />
      <line x1="8" y1="8" x2="16" y2="16" />
    </svg>
  );
}

export function IconFlask(props: SVGProps<SVGSVGElement>) {
  return (
    <svg {...base(props)}>
      <path d="M9.5 3h5" />
      <path d="M10.2 3v6.2L4.6 18.4A1.8 1.8 0 0 0 6.2 21h11.6a1.8 1.8 0 0 0 1.6-2.6L13.8 9.2V3" />
      <line x1="8.3" y1="14.5" x2="15.7" y2="14.5" />
    </svg>
  );
}

export function IconWifi(props: SVGProps<SVGSVGElement>) {
  return (
    <svg {...base(props)}>
      <path d="M2.5 8.5a15 15 0 0 1 19 0" />
      <path d="M5.7 12.2a10.6 10.6 0 0 1 12.6 0" />
      <path d="M9 15.8a5.8 5.8 0 0 1 6 0" />
      <line x1="12" y1="19.5" x2="12" y2="19.6" />
    </svg>
  );
}

export function IconWifiOff(props: SVGProps<SVGSVGElement>) {
  return (
    <svg {...base(props)}>
      <line x1="2" y1="2" x2="22" y2="22" />
      <path d="M8.5 5.4A15 15 0 0 1 21.5 8.5" />
      <path d="M2.5 8.5a15 15 0 0 1 3.6-2.7" />
      <path d="M5.7 12.2a10.6 10.6 0 0 1 4.6-2.4" />
      <path d="M13.9 10.4a10.6 10.6 0 0 1 4.4 1.8" />
      <path d="M9 15.8a5.8 5.8 0 0 1 6 0" />
      <line x1="12" y1="19.5" x2="12" y2="19.6" />
    </svg>
  );
}

export function IconDatabase(props: SVGProps<SVGSVGElement>) {
  return (
    <svg {...base(props)}>
      <ellipse cx="12" cy="5.5" rx="8" ry="3" />
      <path d="M4 5.5v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6" />
      <path d="M4 11.5v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6" />
    </svg>
  );
}

export function IconClock(props: SVGProps<SVGSVGElement>) {
  return (
    <svg {...base(props)}>
      <circle cx="12" cy="12" r="9" />
      <polyline points="12 7.5 12 12 15.5 14" />
    </svg>
  );
}

export function IconChevronDown(props: SVGProps<SVGSVGElement>) {
  return (
    <svg {...base(props)}>
      <polyline points="5.5 8.5 12 15 18.5 8.5" />
    </svg>
  );
}

export function IconGauge(props: SVGProps<SVGSVGElement>) {
  return (
    <svg {...base(props)}>
      <path d="M4 15a8 8 0 1 1 16 0" />
      <line x1="12" y1="15" x2="15.2" y2="10.2" />
      <line x1="12" y1="15" x2="12" y2="15.1" />
    </svg>
  );
}

export function IconShield(props: SVGProps<SVGSVGElement>) {
  return (
    <svg {...base(props)}>
      <path d="M12 3.3 5 6v6c0 4.5 3 7.6 7 8.7 4-1.1 7-4.2 7-8.7V6l-7-2.7Z" />
    </svg>
  );
}

export function IconLayers(props: SVGProps<SVGSVGElement>) {
  return (
    <svg {...base(props)}>
      <polygon points="12 3 21 8 12 13 3 8 12 3" />
      <polyline points="3 13.5 12 18.5 21 13.5" />
      <polyline points="3 18.5 12 23 21 18.5" />
    </svg>
  );
}

export function IconHistoryClock(props: SVGProps<SVGSVGElement>) {
  return (
    <svg {...base(props)}>
      <path d="M3.5 9a8.5 8.5 0 1 1 .6 6.3" />
      <polyline points="3 4 3.5 9 8.5 8.3" />
      <polyline points="12 8 12 12.3 15 14.3" />
    </svg>
  );
}

export function IconSearch(props: SVGProps<SVGSVGElement>) {
  return (
    <svg {...base(props)}>
      <circle cx="10.8" cy="10.8" r="6.3" />
      <line x1="15.5" y1="15.5" x2="20.5" y2="20.5" />
    </svg>
  );
}

export function IconAlertOctagon(props: SVGProps<SVGSVGElement>) {
  return (
    <svg {...base(props)}>
      <polygon points="7.9 2.5 16.1 2.5 21.5 7.9 21.5 16.1 16.1 21.5 7.9 21.5 2.5 16.1 2.5 7.9" />
      <line x1="12" y1="8" x2="12" y2="12.5" />
      <line x1="12" y1="15.5" x2="12" y2="15.6" />
    </svg>
  );
}

export function IconX(props: SVGProps<SVGSVGElement>) {
  return (
    <svg {...base(props)}>
      <line x1="6" y1="6" x2="18" y2="18" />
      <line x1="18" y1="6" x2="6" y2="18" />
    </svg>
  );
}

export function IconBell(props: SVGProps<SVGSVGElement>) {
  return (
    <svg {...base(props)}>
      <path d="M6 9.5a6 6 0 0 1 12 0c0 4.2 1.3 5.8 2 6.5H4c.7-.7 2-2.3 2-6.5Z" />
      <path d="M10 19a2 2 0 0 0 4 0" />
    </svg>
  );
}

export function IconBellOff(props: SVGProps<SVGSVGElement>) {
  return (
    <svg {...base(props)}>
      <path d="M8.2 6.2A6 6 0 0 1 18 9.5c0 3 .6 4.6 1.2 5.5" />
      <path d="M6 9.5c0 4.2-1.3 5.8-2 6.5h11" />
      <path d="M10 19a2 2 0 0 0 4 0" />
      <line x1="3" y1="3" x2="21" y2="21" />
    </svg>
  );
}
