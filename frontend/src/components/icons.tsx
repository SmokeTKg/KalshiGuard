/** Iconos SVG en línea (24x24, trazo `currentColor`) usados por la interfaz.
 * Se dibujan con el color y el tamaño que fije el CSS del contenedor, así que
 * ningún componente necesita pasarles props de estilo. Todos son decorativos
 * (`aria-hidden`): el texto adyacente ya transmite el significado. Solo
 * existen aquí los iconos que la interfaz usa de verdad. */

import type { SVGProps } from "react";

type Props = SVGProps<SVGSVGElement>;

const base = {
  viewBox: "0 0 24 24",
  fill: "none",
  stroke: "currentColor",
  strokeWidth: 2,
  strokeLinecap: "round",
  strokeLinejoin: "round",
  "aria-hidden": true,
} as const;

export function IconEscudo(props: Props) {
  return (
    <svg {...base} {...props}>
      <path d="M12 3l7 3v6c0 4.2-2.9 7.7-7 9-4.1-1.3-7-4.8-7-9V6l7-3z" />
    </svg>
  );
}

export function IconReloj(props: Props) {
  return (
    <svg {...base} {...props}>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 7v5l3 2" />
    </svg>
  );
}

export function IconCalendario(props: Props) {
  return (
    <svg {...base} {...props}>
      <rect x="3" y="5" width="18" height="16" rx="2" />
      <path d="M3 10h18M8 3v4M16 3v4" />
    </svg>
  );
}

export function IconSube(props: Props) {
  return (
    <svg {...base} {...props}>
      <path d="M4 17l6-6 4 4 6-7" />
      <path d="M15 8h5v5" />
    </svg>
  );
}

export function IconBaja(props: Props) {
  return (
    <svg {...base} {...props}>
      <path d="M4 7l6 6 4-4 6 7" />
      <path d="M15 16h5v-5" />
    </svg>
  );
}

export function IconPausa(props: Props) {
  return (
    <svg {...base} {...props}>
      <circle cx="12" cy="12" r="9" />
      <path d="M10 9v6M14 9v6" />
    </svg>
  );
}

export function IconAlerta(props: Props) {
  return (
    <svg {...base} {...props}>
      <path d="M10.3 4.3L2.6 18a2 2 0 001.7 3h15.4a2 2 0 001.7-3L13.7 4.3a2 2 0 00-3.4 0z" />
      <path d="M12 9v4M12 17h.01" />
    </svg>
  );
}

export function IconProhibido(props: Props) {
  return (
    <svg {...base} {...props}>
      <circle cx="12" cy="12" r="9" />
      <path d="M5.6 5.6l12.8 12.8" />
    </svg>
  );
}

export function IconMatraz(props: Props) {
  return (
    <svg {...base} {...props}>
      <path d="M9 3h6M10 3v6L5 18a2 2 0 001.7 3h10.6A2 2 0 0019 18l-5-9V3" />
      <path d="M7.5 14h9" />
    </svg>
  );
}

export function IconCampana(props: Props) {
  return (
    <svg {...base} {...props}>
      <path d="M18 8a6 6 0 10-12 0c0 6-2 7-2 7h16s-2-1-2-7" />
      <path d="M13.7 20a2 2 0 01-3.4 0" />
    </svg>
  );
}

export function IconCampanaApagada(props: Props) {
  return (
    <svg {...base} {...props}>
      <path d="M13.7 20a2 2 0 01-3.4 0" />
      <path d="M18.6 12.7C18.9 11.8 19 10.9 19 10a7 7 0 00-11.4-5.4" />
      <path d="M5.3 5.3A7 7 0 005 8c0 6-2 7-2 7h13" />
      <path d="M2 2l20 20" />
    </svg>
  );
}

export function IconCerrar(props: Props) {
  return (
    <svg {...base} {...props}>
      <path d="M18 6L6 18M6 6l12 12" />
    </svg>
  );
}

export function IconConectado(props: Props) {
  return (
    <svg {...base} {...props}>
      <path d="M5 12.5a10 10 0 0114 0" />
      <path d="M8.5 16a5 5 0 017 0" />
      <path d="M12 19.5h.01" />
    </svg>
  );
}

export function IconDesconectado(props: Props) {
  return (
    <svg {...base} {...props}>
      <path d="M2 2l20 20" />
      <path d="M9 16a5 5 0 016.5-.6" />
      <path d="M5 12.5a10 10 0 015.5-2.8" />
      <path d="M18.8 12.4a10 10 0 00-4-2.3" />
      <path d="M12 19.5h.01" />
    </svg>
  );
}

export function IconBase(props: Props) {
  return (
    <svg {...base} {...props}>
      <ellipse cx="12" cy="6" rx="8" ry="3" />
      <path d="M4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6" />
      <path d="M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3" />
    </svg>
  );
}

export function IconMedidor(props: Props) {
  return (
    <svg {...base} {...props}>
      <path d="M4 18a8 8 0 1116 0" />
      <path d="M12 18l4-5" />
    </svg>
  );
}

export function IconMotor(props: Props) {
  return (
    <svg {...base} {...props}>
      <rect x="8" y="8" width="8" height="8" rx="1.5" />
      <path d="M10 3v3M14 3v3M10 18v3M14 18v3M3 10h3M3 14h3M18 10h3M18 14h3" />
    </svg>
  );
}

export function IconBuscar(props: Props) {
  return (
    <svg {...base} {...props}>
      <circle cx="11" cy="11" r="7" />
      <path d="M20 20l-3.5-3.5" />
    </svg>
  );
}

export function IconCapas(props: Props) {
  return (
    <svg {...base} {...props}>
      <path d="M12 3l9 5-9 5-9-5 9-5z" />
      <path d="M3 13l9 5 9-5" />
    </svg>
  );
}

export function IconGrafica(props: Props) {
  return (
    <svg {...base} {...props}>
      <path d="M3 20h18" />
      <path d="M5 16l4-5 3 3 5-7" />
    </svg>
  );
}

export function IconFlecha(props: Props) {
  return (
    <svg {...base} {...props}>
      <path d="M9 18l6-6-6-6" />
    </svg>
  );
}
