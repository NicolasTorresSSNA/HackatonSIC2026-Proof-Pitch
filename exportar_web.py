"""Exporta los resultados del pipeline de app.py a assets/js/data.js para la demo web (GitHub Pages).

GitHub Pages solo sirve archivos estáticos, así que la demo web no puede correr Python. Este script
ejecuta el mismo pipeline que la app Streamlit para los 3 rubros (panaderia, pizzeria, tienda_regalos)
y guarda los resultados en assets/js/data.js.

Uso: python exportar_web.py   (volver a correrlo si cambian data/ o la lógica de app.py)
"""
from __future__ import annotations

import json
import sys
import types
from datetime import date
from pathlib import Path

# app.py importa streamlit y plotly al inicio, pero el pipeline no los usa: se reemplazan por módulos
# vacíos para poder exportar sin instalarlos.
for name in ("streamlit", "plotly", "plotly.graph_objects", "plotly.subplots"):
    if name not in sys.modules:
        try:
            __import__(name)
        except ImportError:
            mod = types.ModuleType(name)
            mod.make_subplots = None
            sys.modules[name] = mod

import app  # noqa: E402

SALIDA = Path(__file__).resolve().parent / "assets" / "js" / "data.js"


def _records(df, cols):
    return [{c: (v.item() if hasattr(v, "item") else v) for c, v in zip(cols, fila)} for fila in df[cols].itertuples(index=False)]


def _export_single(dataset_key: str) -> dict:
    cfg = app.DATASETS_CATALOG[dataset_key]
    res = app.run_full_pipeline(dataset_key=dataset_key, margen_bruto_pct=float(cfg["margen_default"]))
    datasets = res["datasets"]
    diag = res["diagnostico"]
    pred = res["prediccion"]
    series = diag["series"]

    gap = app._estimate_digital_gap_stats(datasets["consultas"], datasets["pedidos"])
    mensual = app._compute_monthly_sales(datasets["ventas"])
    completos = mensual[mensual["dias_abiertos"] >= 15]
    if completos.empty:
        completos = mensual
    verano = completos[completos["periodo"].str[-2:].isin(["01", "02"])]

    return {
        "generado": date.today().isoformat(),
        "meta": {
            "key": dataset_key,
            "nombre": cfg["nombre"],
            "etiqueta": cfg["etiqueta"],
            "rango_texto": cfg["rango_texto"],
            "ventas_csv": cfg["ventas"],
            "margen_default": cfg["margen_default"],
            "rubro_texto": cfg["rubro_texto"],
            "franja_peak": cfg["franja_peak"],
            "habilidad_rubro": cfg["habilidad_rubro"],
        },
        "kpis": diag["kpis"],
        "cuello_botella": diag["cuello_botella"],
        "resumen_estado": diag["resumen_estado"],
        "alertas": diag["alertas"],
        "ventas_mensuales": _records(series["ventas_mensuales"], ["periodo", "ventas_clp", "boletas", "dias_abiertos"]),
        "categorias": _records(series["categorias"], ["categoria", "ventas_clp", "participacion_pct"]),
        "saturacion_horaria": _records(
            series["saturacion_horaria"], ["hora_num", "boletas_meson_dia", "pct_sin_respuesta"]
        ),
        "conversion_por_demora": _records(series["conversion_por_demora"], ["tramo", "consultas", "conversion_pct"]),
        "prediccion": {
            "tendencia": pred["tendencia"],
            "proyeccion": _records(pred["proyeccion"], ["periodo", "ventas_base_clp", "ventas_con_mejora_clp"]),
            "oportunidades": pred["oportunidades"],
        },
        # Insumos del simulador (la demo web recalcula los escenarios en JS con la misma fórmula que app.py)
        "simulador": {
            "brecha_mensual_anual_clp": gap["brecha_mensual_anual_clp"],
            "brecha_mensual_verano_clp": gap["brecha_mensual_verano_clp"],
            "recuperacion_pedidos_mes_clp": gap["recuperacion_pedidos_mes_clp"],
            "ventas_ref_verano_clp": round(float(verano["ventas_clp"].mean()), 0) if not verano.empty else None,
            "ventas_ref_anual_clp": round(float(completos["ventas_clp"].mean()), 0),
        },
    }


def main() -> None:
    all_datasets = {key: _export_single(key) for key in ("panaderia", "pizzeria", "tienda_regalos")}

    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(
        "// Generado por exportar_web.py desde data/ y app.py. No editar a mano.\n"
        "window.IMPULSO_DATASETS = " + json.dumps(all_datasets, ensure_ascii=False, indent=1, default=float) + ";\n"
        "window.IMPULSO_DATA = window.IMPULSO_DATASETS.panaderia;\n",
        encoding="utf-8",
    )
    print(f"Escrito {SALIDA} ({SALIDA.stat().st_size / 1024:.1f} KB) con {len(all_datasets)} datasets.")


if __name__ == "__main__":
    main()
