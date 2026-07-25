/** Panel lateral de detalles. Aquí vive toda la información técnica
 * (identificador interno, título original de Kalshi, motivos completos,
 * versión del modelo) que no debe ensuciar la vista principal ni la tabla del
 * historial.
 *
 * Se cierra con Escape o con el botón, y devuelve el foco al elemento que lo
 * abrió para no perder la posición al navegar con teclado. */

import { useEffect, useRef, type ReactNode } from "react";

import { IconCerrar } from "./icons";
import { TEXTOS } from "../content/textos";

export interface FilaDetalle {
  clave: string;
  valor: ReactNode;
  /** Identificadores y hashes: se muestran en monoespaciada y se permiten
   * partir para que nunca desborden el panel. */
  mono?: boolean;
}

interface PanelDetallesProps {
  titulo: string;
  filas: FilaDetalle[];
  onCerrar: () => void;
}

export function PanelDetalles({ titulo, filas, onCerrar }: PanelDetallesProps) {
  const cerrarRef = useRef<HTMLButtonElement>(null);
  const origenRef = useRef<Element | null>(null);

  useEffect(() => {
    origenRef.current = document.activeElement;
    cerrarRef.current?.focus();

    function alPulsar(evento: KeyboardEvent) {
      if (evento.key === "Escape") {
        onCerrar();
      }
    }
    document.addEventListener("keydown", alPulsar);

    return () => {
      document.removeEventListener("keydown", alPulsar);
      if (origenRef.current instanceof HTMLElement) {
        origenRef.current.focus();
      }
    };
  }, [onCerrar]);

  return (
    <>
      <div className="panel-fondo" onClick={onCerrar} aria-hidden="true" />
      <aside className="panel" role="dialog" aria-modal="true" aria-labelledby="titulo-panel">
        <header className="panel__encabezado">
          <h2 className="panel__titulo" id="titulo-panel">
            {titulo}
          </h2>
          <button
            type="button"
            ref={cerrarRef}
            className="boton boton--icono"
            onClick={onCerrar}
            aria-label={TEXTOS.cerrarPanel}
            style={{ marginLeft: "auto" }}
          >
            <IconCerrar />
          </button>
        </header>

        <dl className="panel__lista">
          {filas.map((fila) => (
            <div className="panel__fila" key={fila.clave}>
              <dt className="panel__clave">{fila.clave}</dt>
              <dd className={`panel__valor ${fila.mono ? "panel__valor--mono" : ""}`}>
                {fila.valor}
              </dd>
            </div>
          ))}
        </dl>
      </aside>
    </>
  );
}
