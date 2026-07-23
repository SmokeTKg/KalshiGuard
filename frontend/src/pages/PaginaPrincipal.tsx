import { useState } from "react";

import { TEXTOS } from "../content/textos";
import { useDecisionPresentation } from "../hooks/useDecisionPresentation";
import { useEstadoSistema } from "../hooks/useEstadoSistema";

export function PaginaPrincipal() {
  const { data: estado } = useEstadoSistema();
  const { data: decision, isLoading, isError } = useDecisionPresentation();
  const [mostrarRazones, setMostrarRazones] = useState(false);

  return (
    <main>
      <header>
        <h1>{TEXTOS.nombreApp}</h1>
        <p>{TEXTOS.subtitulo}</p>
      </header>

      <section aria-live="polite">
        {isLoading && <p>{TEXTOS.cargandoMercado}</p>}
        {isError && <p role="alert">{TEXTOS.sinConexionBackend}</p>}

        {!isLoading && !isError && !decision?.mercado && (
          <>
            <p>{TEXTOS.sinMercadosCompatibles}</p>
            <p>{TEXTOS.explicacionSinMercados}</p>
          </>
        )}

        {decision?.mercado && (
          <>
            <article aria-labelledby="pregunta-mercado">
              <h2 id="pregunta-mercado">{decision.mercado.pregunta}</h2>
              <p>
                {TEXTOS.estadoMercadoEtiqueta}: {decision.mercado.estado}
                {decision.mercado.cierre && (
                  <>
                    {" "}
                    — {TEXTOS.cierreMercadoEtiqueta}:{" "}
                    {new Date(decision.mercado.cierre).toLocaleString("es")}
                  </>
                )}
              </p>
            </article>

            <article aria-labelledby="decision-principal">
              <h2 id="decision-principal">{decision.resultado.codigo}</h2>
              <p>{decision.resultado.resumen}</p>
              {decision.resultado.lado_favorecido && (
                <p>
                  <strong>
                    {TEXTOS.favoreceEnEsteMercado}: {decision.resultado.lado_favorecido}
                  </strong>
                </p>
              )}
            </article>

            {decision.probabilidad && (
              <section aria-labelledby="probabilidad-titulo">
                <h3 id="probabilidad-titulo">{TEXTOS.tituloProbabilidad}</h3>
                {decision.probabilidad.estimada_porcentaje !== null && (
                  <p>
                    {TEXTOS.probabilidadEstimadaEtiqueta}: {decision.probabilidad.estimada_porcentaje} %
                  </p>
                )}
                {decision.probabilidad.mercado_porcentaje !== null && (
                  <p>
                    {TEXTOS.probabilidadMercadoEtiqueta}: {decision.probabilidad.mercado_porcentaje} %
                  </p>
                )}
                {decision.probabilidad.intervalo_texto && (
                  <p>
                    {TEXTOS.intervaloEstimadoEtiqueta}: {decision.probabilidad.intervalo_texto}
                  </p>
                )}
              </section>
            )}

            {decision.ventaja && (
              <section aria-labelledby="ventaja-titulo">
                <h3 id="ventaja-titulo">{TEXTOS.tituloVentaja}</h3>
                <p>
                  <strong>{decision.ventaja.texto}</strong>
                </p>
              </section>
            )}

            <section aria-labelledby="riesgo-titulo">
              <h3 id="riesgo-titulo">
                {TEXTOS.tituloRiesgoPrefijo}: {decision.riesgo.nivel}
              </h3>
              <p>{decision.riesgo.texto}</p>
            </section>

            <section aria-labelledby="calidad-titulo">
              <h3 id="calidad-titulo">
                {TEXTOS.tituloCalidadPrefijo}: {decision.calidad_datos.nivel}
              </h3>
              <p>{decision.calidad_datos.texto}</p>
            </section>

            {decision.razones.length > 0 && (
              <section>
                <button type="button" onClick={() => setMostrarRazones((valor) => !valor)}>
                  {TEXTOS.verPorQue}
                </button>
                {mostrarRazones && (
                  <ul>
                    {decision.razones.map((razon) => (
                      <li key={razon}>{razon}</li>
                    ))}
                  </ul>
                )}
              </section>
            )}

            <footer>
              <p>{decision.aviso}</p>
            </footer>
          </>
        )}
      </section>

      <section aria-labelledby="estado-sistema-titulo">
        <h2 id="estado-sistema-titulo">{TEXTOS.estadoSistema}</h2>
        <ul>
          <li>
            {TEXTOS.kalshiConectado}: {estado?.kalshi_conectado ? "Sí" : "No"}
          </li>
          <li>
            {TEXTOS.binanceConectado}: {estado?.binance_conectado ? "Sí" : "No"}
          </li>
          <li>
            {TEXTOS.datosActualizados}: {estado?.datos_actualizados ? "Sí" : "No"}
          </li>
          {estado?.deriva && (
            <li>
              {TEXTOS.estadoDeriva}: {estado.deriva}
            </li>
          )}
        </ul>
      </section>

      {!decision?.mercado && (
        <footer>
          <p>{TEXTOS.avisoRiesgo}</p>
        </footer>
      )}
    </main>
  );
}
