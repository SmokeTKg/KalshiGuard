import { TEXTOS } from "../content/textos";
import { useEstadoSistema } from "../hooks/useEstadoSistema";

export function PaginaPrincipal() {
  const { data, isLoading, isError } = useEstadoSistema();

  return (
    <main>
      <header>
        <h1>{TEXTOS.nombreApp}</h1>
        <p>{TEXTOS.subtitulo}</p>
      </header>

      <section aria-live="polite">
        {isLoading && <p>{TEXTOS.cargandoMercado}</p>}
        {isError && <p role="alert">{TEXTOS.sinConexionBackend}</p>}
        {!isLoading && !isError && (
          <>
            <p>{TEXTOS.sinMercadosCompatibles}</p>
            <p>{TEXTOS.explicacionSinMercados}</p>
          </>
        )}
      </section>

      <section aria-labelledby="estado-sistema-titulo">
        <h2 id="estado-sistema-titulo">{TEXTOS.estadoSistema}</h2>
        <ul>
          <li>
            {TEXTOS.kalshiConectado}: {data?.kalshi_conectado ? "Sí" : "No"}
          </li>
          <li>
            {TEXTOS.binanceConectado}: {data?.binance_conectado ? "Sí" : "No"}
          </li>
          <li>
            {TEXTOS.datosActualizados}: {data?.datos_actualizados ? "Sí" : "No"}
          </li>
        </ul>
      </section>

      <footer>
        <p>{TEXTOS.avisoRiesgo}</p>
      </footer>
    </main>
  );
}
