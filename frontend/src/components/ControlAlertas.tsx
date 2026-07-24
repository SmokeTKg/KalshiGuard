/** Control discreto del encabezado (sección 7): muestra si las alertas están
 * activadas, silenciadas o bloqueadas por el navegador, y permite
 * activar/silenciar el sonido con un clic — el mismo clic sirve como el
 * "gesto inicial discreto" que desbloquea el audio y solicita el permiso de
 * notificaciones (sección 5 y 6), sin ningún botón de prueba separado. */

import { IconBell, IconBellOff } from "./icons";
import { TEXTOS } from "../content/textos";

interface ControlAlertasProps {
  bloqueado: boolean;
  silenciado: boolean;
  onClick: () => void;
}

export function ControlAlertas({ bloqueado, silenciado, onClick }: ControlAlertasProps) {
  const etiqueta = bloqueado
    ? TEXTOS.alertasBloqueadasEtiqueta
    : silenciado
      ? TEXTOS.alertasSilenciadasEtiqueta
      : TEXTOS.alertasActivadasEtiqueta;

  const clases = [
    "control-alertas",
    bloqueado ? "control-alertas--bloqueado" : silenciado ? "control-alertas--silenciado" : "control-alertas--activo",
  ].join(" ");

  return (
    <button
      type="button"
      className={clases}
      onClick={onClick}
      title={TEXTOS.activarAlertasTitulo}
      aria-pressed={!silenciado}
    >
      {silenciado || bloqueado ? <IconBellOff /> : <IconBell />}
      <span className="control-alertas__texto">{etiqueta}</span>
    </button>
  );
}
