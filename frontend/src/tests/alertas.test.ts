import { describe, expect, it } from "vitest";

import { claveEvaluacion, esMinutoDeEvaluacionEsperado, esSenalOperable } from "../utils/alertas";
import type { DecisionPresentacion } from "../types/presentacion";

function decisionBase(sobrescrituras: Partial<DecisionPresentacion> = {}): DecisionPresentacion {
  return {
    mercado: {
      id: "KXBTC-TEST",
      pregunta: "¿Bitcoin estará por encima de $100,000?",
      estado: "ABIERTO",
      cierre: "2026-01-01T12:00:00Z",
      tiempo_restante_segundos: 3600,
    },
    resultado: {
      codigo: "SUBE",
      titulo: "Se espera una subida",
      lado_favorecido: "SÍ",
      resumen: "Los datos favorecen una subida de Bitcoin.",
    },
    probabilidad: { estimada_porcentaje: 64, mercado_porcentaje: 55, intervalo_texto: null },
    ventaja: null,
    motor_origen: "Motor inicial",
    aprendizaje_estado: "Validación en curso",
    riesgo: { nivel: "MEDIO", texto: "" },
    calidad_datos: { nivel: "BUENA", texto: "" },
    razones: [],
    actualizado_en: "2026-01-01T11:14:00Z",
    aviso: "",
    ...sobrescrituras,
  };
}

describe("claveEvaluacion", () => {
  it("combina el mercado y la hora de evaluación", () => {
    expect(claveEvaluacion("KXBTC-TEST", "2026-01-01T11:14:00Z")).toBe(
      "KXBTC-TEST::2026-01-01T11:14:00Z",
    );
  });

  it("produce claves distintas para evaluaciones distintas del mismo mercado", () => {
    const a = claveEvaluacion("KXBTC-TEST", "2026-01-01T11:14:00Z");
    const b = claveEvaluacion("KXBTC-TEST", "2026-01-01T11:29:00Z");
    expect(a).not.toBe(b);
  });
});

describe("esSenalOperable", () => {
  it("SUBE con buena calidad y mercado abierto es operable", () => {
    expect(esSenalOperable(decisionBase())).toBe(true);
  });

  it("BAJA con calidad aceptable también es operable", () => {
    const decision = decisionBase({
      resultado: { codigo: "BAJA", titulo: "", lado_favorecido: "NO", resumen: "" },
      calidad_datos: { nivel: "ACEPTABLE", texto: "" },
    });
    expect(esSenalOperable(decision)).toBe(true);
  });

  it.each(["NO OPERAR", "VALIDACIÓN EN CURSO", "FALTAN DATOS", "MERCADO NO COMPATIBLE"])(
    "%s nunca es operable, sin importar la calidad de datos",
    (codigo) => {
      const decision = decisionBase({
        resultado: { codigo, titulo: "", lado_favorecido: null, resumen: "" },
        calidad_datos: { nivel: "BUENA", texto: "" },
      });
      expect(esSenalOperable(decision)).toBe(false);
    },
  );

  it("SUBE/BAJA con calidad insuficiente no es operable", () => {
    const decision = decisionBase({ calidad_datos: { nivel: "INSUFICIENTE", texto: "" } });
    expect(esSenalOperable(decision)).toBe(false);
  });

  it("SUBE/BAJA en un mercado que ya no está abierto no es operable", () => {
    const decision = decisionBase({
      mercado: { ...decisionBase().mercado, estado: "CERRADO" },
    });
    expect(esSenalOperable(decision)).toBe(false);
  });
});

describe("esMinutoDeEvaluacionEsperado", () => {
  it("acepta un instante cuyo minuto coincide con la programación", () => {
    expect(esMinutoDeEvaluacionEsperado("2026-01-01T11:14:00Z", [14, 29, 44, 59])).toBe(true);
    expect(esMinutoDeEvaluacionEsperado("2026-01-01T11:59:30Z", [14, 29, 44, 59])).toBe(true);
  });

  it("rechaza un instante fuera de los minutos programados", () => {
    expect(esMinutoDeEvaluacionEsperado("2026-01-01T11:15:00Z", [14, 29, 44, 59])).toBe(false);
  });

  it("sin minutos conocidos todavía, no bloquea (permisivo, no inventa un rechazo)", () => {
    expect(esMinutoDeEvaluacionEsperado("2026-01-01T11:15:00Z", [])).toBe(true);
  });
});
