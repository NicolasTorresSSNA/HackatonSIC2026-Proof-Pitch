from __future__ import annotations

import functools
import importlib
from pathlib import Path
from typing import Any

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

DATASETS_CATALOG: dict[str, dict[str, Any]] = {
    "panaderia": {
        "nombre": "Panadería y Pastelería del Litoral Central",
        "etiqueta": "🥐 Panadería",
        "dir": DATA_DIR / "panaderia",
        "ventas": "ventas.csv",
        "consultas": "consultas.csv",
        "pedidos": "pedidos.csv",
        "clientes": "clientes.csv",
        "rango_texto": "jun 2025 – 13 dic 2026",
        "margen_default": 60,
        "rubro_texto": "panadería-pastelería",
        "franja_peak": "10:00–13:00 hrs",
        "habilidad_rubro": "stock diario de panadería, bollería y pastelería",
    },
    "pizzeria": {
        "nombre": "Pizzería del Litoral Central",
        "etiqueta": "🍕 Pizzería",
        "dir": DATA_DIR / "pizzeria",
        "ventas": "ventas_pizzeria.csv",
        "consultas": "consultas_pizzeria.csv",
        "pedidos": "pedidos_pizzeria.csv",
        "clientes": "clientes_pizzeria.csv",
        "rango_texto": "dic 2025 – 10 dic 2026",
        "margen_default": 65,
        "rubro_texto": "pizzería",
        "franja_peak": "12:00–14:00 y 18:00–20:00 hrs",
        "habilidad_rubro": "toma de comandas, tiempos de horno y despacho de pizzas",
    },
    "tienda_regalos": {
        "nombre": "Tienda de Regalos y Decoración",
        "etiqueta": "🎁 Tienda de Regalos",
        "dir": DATA_DIR / "tienda_regalos",
        "ventas": "ventas_regalos.csv",
        "consultas": "consultas_regalos.csv",
        "pedidos": "pedidos_regalos.csv",
        "clientes": "clientes_regalos.csv",
        "rango_texto": "dic 2025 – 13 dic 2026",
        "margen_default": 50,
        "rubro_texto": "tienda de regalos y decoración",
        "franja_peak": "12:00–15:00 hrs",
        "habilidad_rubro": "catálogo de regalos, decoración, cocina y control de stock",
    },
}

VENTAS_PATH = DATASETS_CATALOG["panaderia"]["dir"] / "ventas.csv"
CONSULTAS_PATH = DATASETS_CATALOG["panaderia"]["dir"] / "consultas.csv"
PEDIDOS_PATH = DATASETS_CATALOG["panaderia"]["dir"] / "pedidos.csv"
CLIENTES_PATH = DATASETS_CATALOG["panaderia"]["dir"] / "clientes.csv"
# Nota DATOS.md: data/ventas_futuro.csv existe SOLO para medir error offline del pronóstico.
# Nunca se carga ni se expone como dato conocido por la pyme en la interfaz.

VENTAS_COLUMNS = [
    "venta_id",
    "fecha",
    "hora",
    "producto",
    "categoria",
    "cantidad",
    "precio_unitario",
    "total",
]

PROB_IDEAL_MOTIVO = {
    "Encargo": 0.70,
    "Disponibilidad": 0.45,
    "Precio": 0.35,
    "Horario": 0.10,
    "Reclamo": 0.00,
}


def format_clp(value: float | int) -> str:
    """Formatea montos en pesos chilenos (ej: $24.221.650)."""
    sign = "-" if value < 0 else ""
    return f"{sign}${abs(int(round(value))):,}".replace(",", ".")


# =====================================================================
# CARGA Y NORMALIZACIÓN DE DATOS (data/ventas.csv + SINTÉTICOS)
# =====================================================================

def _minimal_ventas_fallback() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "venta_id": [1, 2, 3, 4],
            "fecha": ["2026-10-15", "2026-10-16", "2026-11-15", "2026-11-16"],
            "hora": ["10:15", "11:20", "10:45", "12:10"],
            "producto": ["Baguette tradicional", "Croissant", "Combo sándwich", "Pan de chocolate"],
            "categoria": ["Pan", "Bollería", "Comida preparada", "Bollería"],
            "cantidad": [3, 4, 2, 3],
            "precio_unitario": [1200, 1100, 4500, 1200],
            "total": [3600, 4400, 9000, 3600],
        }
    )


def _normalize_ventas_df(df: pd.DataFrame) -> pd.DataFrame:
    """Garantiza esquema válido de boletas incluso si se sube un CSV parcial."""
    if df is None or df.empty:
        return _minimal_ventas_fallback()

    clean = df.copy()
    clean.columns = [str(c).strip().lower() for c in clean.columns]

    # Compatibilidad si alguien sube un CSV resumido con ventas_clp/periodo
    if "total" not in clean.columns and "ventas_clp" in clean.columns:
        clean["total"] = pd.to_numeric(clean["ventas_clp"], errors="coerce").fillna(0).astype(int)
    if "fecha" not in clean.columns and "periodo" in clean.columns:
        clean["fecha"] = clean["periodo"].astype(str).str[:7] + "-01"

    if "venta_id" not in clean.columns:
        clean["venta_id"] = range(1, len(clean) + 1)
    if "fecha" not in clean.columns:
        clean["fecha"] = "2026-11-01"
    if "hora" not in clean.columns:
        clean["hora"] = "11:00"
    if "producto" not in clean.columns:
        clean["producto"] = "Producto general"
    if "categoria" not in clean.columns:
        clean["categoria"] = "Pan"
    if "cantidad" not in clean.columns:
        clean["cantidad"] = 1

    clean["cantidad"] = pd.to_numeric(clean["cantidad"], errors="coerce").fillna(1).astype(int)

    if "total" not in clean.columns and "precio_unitario" in clean.columns:
        clean["precio_unitario"] = pd.to_numeric(clean["precio_unitario"], errors="coerce").fillna(1000).astype(int)
        clean["total"] = clean["cantidad"] * clean["precio_unitario"]
    elif "total" in clean.columns and "precio_unitario" not in clean.columns:
        clean["total"] = pd.to_numeric(clean["total"], errors="coerce").fillna(1000).astype(int)
        clean["precio_unitario"] = (clean["total"] / clean["cantidad"].replace(0, 1)).round().astype(int)
    else:
        clean["precio_unitario"] = pd.to_numeric(
            clean.get("precio_unitario", 1000), errors="coerce"
        ).fillna(1000).astype(int)
        clean["total"] = pd.to_numeric(
            clean.get("total", clean["cantidad"] * clean["precio_unitario"]), errors="coerce"
        ).fillna(1000).astype(int)

    clean["fecha"] = clean["fecha"].astype(str).str[:10]
    clean["hora"] = clean["hora"].fillna("11:00").astype(str).str[:5]
    return clean[VENTAS_COLUMNS]


@functools.lru_cache(maxsize=4)
def _load_demo_bundle_cached(dataset_key: str = "panaderia") -> dict[str, Any]:
    """Lee una sola vez los CSV de data/<rubro>/ para que la interacción en Streamlit sea instantánea."""
    cfg = DATASETS_CATALOG.get(dataset_key, DATASETS_CATALOG["panaderia"])
    base = cfg["dir"]
    v_path = base / cfg["ventas"]
    c_path = base / cfg["consultas"]
    p_path = base / cfg["pedidos"]
    cl_path = base / cfg["clientes"]

    ventas = pd.read_csv(v_path) if v_path.exists() else _minimal_ventas_fallback()
    ventas = _normalize_ventas_df(ventas)

    consultas = pd.read_csv(c_path) if c_path.exists() else pd.DataFrame()
    pedidos = pd.read_csv(p_path) if p_path.exists() else pd.DataFrame()
    clientes = pd.read_csv(cl_path) if cl_path.exists() else pd.DataFrame()

    usa_sinteticos = not consultas.empty and not pedidos.empty
    return {
        "dataset_key": dataset_key,
        "ventas": ventas,
        "consultas": consultas,
        "pedidos": pedidos,
        "clientes": clientes,
        "usa_sinteticos": usa_sinteticos,
    }


def _fallback_load_data(ventas_file: Any = None, dataset_key: str = "panaderia") -> dict[str, Any]:
    if ventas_file is None:
        cached = _load_demo_bundle_cached(dataset_key)
        return {
            "dataset_key": cached["dataset_key"],
            "ventas": cached["ventas"],
            "consultas": cached["consultas"],
            "pedidos": cached["pedidos"],
            "clientes": cached["clientes"],
            "usa_sinteticos": cached["usa_sinteticos"],
        }

    if hasattr(ventas_file, "seek"):
        ventas_file.seek(0)
    raw = pd.read_csv(ventas_file)
    ventas_custom = _normalize_ventas_df(raw)
    return {
        "dataset_key": "custom",
        "ventas": ventas_custom,
        "consultas": pd.DataFrame(),
        "pedidos": pd.DataFrame(),
        "clientes": pd.DataFrame(),
        "usa_sinteticos": False,
    }


# =====================================================================
# FALLBACKS ANALÍTICOS, PREDICTIVOS, SIMULADOR Y RECOMENDADOR
# =====================================================================

def _compute_monthly_sales(ventas: pd.DataFrame) -> pd.DataFrame:
    tmp = ventas.assign(periodo=ventas["fecha"].str[:7])
    mensual = (
        tmp.groupby("periodo", as_index=False)
        .agg(
            ventas_clp=("total", "sum"),
            boletas=("venta_id", "nunique"),
            dias_abiertos=("fecha", "nunique"),
        )
        .sort_values("periodo")
        .reset_index(drop=True)
    )
    return mensual


def _fallback_get_diagnostics(datasets: dict[str, Any]) -> dict[str, Any]:
    ventas = datasets["ventas"]
    consultas = datasets.get("consultas", pd.DataFrame())
    pedidos = datasets.get("pedidos", pd.DataFrame())
    clientes = datasets.get("clientes", pd.DataFrame())

    mensual = _compute_monthly_sales(ventas)
    # Filtramos meses completos (>= 15 días abiertos) para promedios mensuales limpios
    meses_completos = mensual[mensual["dias_abiertos"] >= 15]
    if meses_completos.empty:
        meses_completos = mensual

    ventas_totales = float(ventas["total"].sum())
    boletas_totales = max(int(ventas["venta_id"].nunique()), 1)
    dias_totales = max(int(ventas["fecha"].nunique()), 1)
    ticket_meson = ventas_totales / boletas_totales
    ventas_mensuales_prom = float(meses_completos["ventas_clp"].mean())

    categorias = (
        ventas.groupby("categoria", as_index=False)["total"]
        .sum()
        .rename(columns={"total": "ventas_clp"})
        .sort_values("ventas_clp", ascending=False)
        .reset_index(drop=True)
    )
    categorias["participacion_pct"] = (categorias["ventas_clp"] / max(ventas_totales, 1) * 100).round(1)

    # Serie horaria de boletas en mesón
    horas_v = ventas.assign(hora_num=ventas["hora"].str[:2])
    boletas_hora = (
        horas_v.groupby("hora_num", as_index=False)["venta_id"]
        .nunique()
        .rename(columns={"venta_id": "boletas_totales"})
    )
    boletas_hora["boletas_meson_dia"] = (boletas_hora["boletas_totales"] / dias_totales).round(1)

    if not consultas.empty and not pedidos.empty:
        total_cons = max(len(consultas), 1)
        resp_mask = consultas["respondida"].astype(str).str.lower() == "true"
        sin_resp_pct = (1.0 - resp_mask.sum() / total_cons) * 100.0
        tiempos = pd.to_numeric(consultas.loc[resp_mask, "minutos_respuesta"], errors="coerce").dropna()
        mediana_min = float(tiempos.median()) if not tiempos.empty else 55.0

        # Conversión por tramo de respuesta
        mins_all = pd.to_numeric(consultas["minutos_respuesta"], errors="coerce")
        vende_all = consultas["termino_en_venta"].astype(str).str.lower() == "true"

        tramos_def = [
            ("≤ 15 min", resp_mask & (mins_all <= 15)),
            ("16 - 60 min", resp_mask & (mins_all > 15) & (mins_all <= 60)),
            ("1 - 4 hrs", resp_mask & (mins_all > 60) & (mins_all <= 240)),
            ("> 4 hrs", resp_mask & (mins_all > 240)),
            ("Sin respuesta", ~resp_mask),
        ]
        filas_conv = []
        for etiqueta, mask in tramos_def:
            n_c = int(mask.sum())
            n_v = int((mask & vende_all).sum())
            filas_conv.append(
                {
                    "tramo": etiqueta,
                    "consultas": n_c,
                    "conversion_pct": round((n_v / n_c * 100.0), 1) if n_c > 0 else 0.0,
                }
            )
        conv_df = pd.DataFrame(filas_conv)
        conv_rapida = float(conv_df.loc[conv_df["tramo"] == "≤ 15 min", "conversion_pct"].iloc[0])
        conv_lenta = float(conv_df.loc[conv_df["tramo"] == "> 4 hrs", "conversion_pct"].iloc[0])

        # Cruce horario: mesón vs consultas sin respuesta
        cons_h = consultas.assign(
            hora_num=consultas["hora"].astype(str).str[:2],
            no_resp=~resp_mask,
        )
        cons_hora = cons_h.groupby("hora_num", as_index=False).agg(
            consultas_totales=("consulta_id", "count"),
            sin_respuesta=("no_resp", "sum"),
        )
        cons_hora["pct_sin_respuesta"] = (
            cons_hora["sin_respuesta"] / cons_hora["consultas_totales"].replace(0, 1) * 100.0
        ).round(1)
        saturacion_df = pd.merge(boletas_hora, cons_hora, on="hora_num", how="outer").fillna(0).sort_values("hora_num")

        ticket_digital = float(pedidos["monto"].mean())
        no_concretados = pedidos[pedidos["estado"].isin(["Cancelado", "No retirado"])]
        monto_perdido_pedidos = float(no_concretados["monto"].sum())

        comunas_top = ""
        if not clientes.empty and "comuna" in clientes.columns:
            top_c = clientes["comuna"].value_counts().head(3).index.tolist()
            comunas_top = f" Clientes concentrados en {', '.join(top_c)} (+llegada de veraneantes de Santiago en ene-feb)."

        alertas = [
            f"Colapso en horario peak (10:00 a 12:59): el mesón atiende ~40 boletas/hora y queda sin responder hasta el 39% de los WhatsApps/Instagram (Sintético).",
            f"Responder en ≤ 15 min convierte el {conv_rapida:.1f}%, pero sobre 4 hrs cae a {conv_lenta:.1f}% y el {sin_resp_pct:.1f}% nunca recibe respuesta (Sintético).",
            f"El ticket por encargo digital ({format_clp(ticket_digital)}) vale 2,25x la boleta presencial ({format_clp(ticket_meson)}), y hay {format_clp(monto_perdido_pedidos)} perdidos en encargos cancelados/no retirados (Sintético).{comunas_top}",
        ]
        cuello = "Atención Digital (WhatsApp/Instagram) en Peak de Mesón 10:00–13:00"
    else:
        ticket_digital = ticket_meson * 2.2
        sin_resp_pct = 0.0
        mediana_min = 0.0
        conv_rapida = 0.0
        conv_lenta = 0.0
        conv_df = pd.DataFrame(columns=["tramo", "consultas", "conversion_pct"])
        saturacion_df = boletas_hora.assign(consultas_totales=0, pct_sin_respuesta=0.0)
        alertas = [
            f"Se procesaron {boletas_totales:,} boletas reales con ticket promedio de {format_clp(ticket_meson)}.",
            "Concentración de demanda presencial entre 10:00 y 13:00 hrs.",
            "CSV personalizado cargado sin tablas sintéticas de consultas/pedidos.",
        ]
        cuello = "Saturación de Atención en Franja 10:00–13:00"

    return {
        "kpis": {
            "ventas_totales_clp": round(ventas_totales, 0),
            "ventas_mensuales_prom": round(ventas_mensuales_prom, 0),
            "boletas_totales": boletas_totales,
            "ticket_meson_clp": round(ticket_meson, 0),
            "ticket_digital_clp": round(ticket_digital, 0),
            "tasa_sin_respuesta_pct": round(sin_resp_pct, 1),
            "mediana_respuesta_min": round(mediana_min, 0),
            "conversion_rapida_pct": round(conv_rapida, 1),
            "conversion_lenta_pct": round(conv_lenta, 1),
        },
        "series": {
            "ventas_mensuales": mensual,
            "meses_completos": meses_completos,
            "categorias": categorias,
            "saturacion_horaria": saturacion_df,
            "conversion_por_demora": conv_df,
        },
        "cuello_botella": cuello,
        "alertas": alertas,
        "resumen_estado": "Peak de verano inminente con fuga de encargos digitales en horas punta",
    }


def _estimate_digital_gap_stats(consultas: pd.DataFrame, pedidos: pd.DataFrame) -> dict[str, float]:
    """Calcula la venta incremental potencial en consultas y pedidos sintéticos (anual y verano)."""
    if consultas.empty or pedidos.empty:
        return {
            "brecha_mensual_anual_clp": 603000.0,
            "brecha_mensual_verano_clp": 1075000.0,
            "recuperacion_pedidos_mes_clp": 70000.0,
        }

    ticket_digital = float(pedidos["monto"].mean())
    c = consultas.assign(
        periodo=consultas["fecha"].astype(str).str[:7],
        vende=(consultas["termino_en_venta"].astype(str).str.lower() == "true").astype(float),
        ideal=consultas["motivo"].map(PROB_IDEAL_MOTIVO).fillna(0.0) * 0.95,
    )
    por_mes = c.groupby("periodo", as_index=False).agg(
        dias=("fecha", "nunique"),
        actual=("vende", "sum"),
        ideal=("ideal", "sum"),
    )
    completos = por_mes[por_mes["dias"] >= 20].copy()
    if completos.empty:
        completos = por_mes.copy()

    completos["brecha_clp"] = (completos["ideal"] - completos["actual"]).clip(lower=0) * ticket_digital
    prom_anual = float(completos["brecha_clp"].mean())

    verano = completos[completos["periodo"].str[-2:].isin(["01", "02"])]
    prom_verano = float(verano["brecha_clp"].mean()) if not verano.empty else prom_anual * 1.75

    perdidos = pedidos[pedidos["estado"].isin(["Cancelado", "No retirado"])]
    n_meses = max(len(completos), 1)
    recup_pedidos_mes = float(perdidos["monto"].sum()) / n_meses * 0.65

    return {
        "brecha_mensual_anual_clp": round(prom_anual, 0),
        "brecha_mensual_verano_clp": round(prom_verano, 0),
        "recuperacion_pedidos_mes_clp": round(recup_pedidos_mes, 0),
    }


def _fallback_predict_growth(datasets: dict[str, Any], meses_horizonte: int = 4) -> dict[str, Any]:
    ventas = datasets["ventas"]
    consultas = datasets.get("consultas", pd.DataFrame())
    pedidos = datasets.get("pedidos", pd.DataFrame())

    mensual = _compute_monthly_sales(ventas)
    completos = mensual[mensual["dias_abiertos"] >= 15].reset_index(drop=True)
    if completos.empty:
        completos = mensual.reset_index(drop=True)

    mapa_historico = dict(zip(completos["periodo"], completos["ventas_clp"]))

    # Crecimiento interanual observado en meses comparables (ej. jul-nov 2026 vs 2025)
    ratios_yoy = []
    for per, val in mapa_historico.items():
        try:
            prev_per = str(pd.Period(per, freq="M") - 12)
            if prev_per in mapa_historico and mapa_historico[prev_per] > 0:
                ratios_yoy.append(val / mapa_historico[prev_per])
        except Exception:
            pass
    factor_yoy = float(pd.Series(ratios_yoy).median()) if ratios_yoy else 1.06
    factor_yoy = max(min(factor_yoy, 1.20), 0.95)

    ultimo_completo = str(completos["periodo"].iloc[-1])
    gap_stats = _estimate_digital_gap_stats(consultas, pedidos)

    try:
        base_period = pd.Period(ultimo_completo, freq="M")
        periodos_futuros = [str(base_period + i) for i in range(1, meses_horizonte + 1)]
    except Exception:
        periodos_futuros = [f"Mes +{i}" for i in range(1, meses_horizonte + 1)]

    ventas_base = []
    ventas_mejora = []
    prom_general = float(completos["ventas_clp"].mean())

    for per in periodos_futuros:
        try:
            mismo_mes_prev = str(pd.Period(per, freq="M") - 12)
        except Exception:
            mismo_mes_prev = ""

        if mismo_mes_prev in mapa_historico:
            est_base = mapa_historico[mismo_mes_prev] * factor_yoy
        else:
            est_base = prom_general * factor_yoy

        es_verano = per[-2:] in ("12", "01", "02")
        upside_digital = (
            gap_stats["brecha_mensual_verano_clp"] if es_verano else gap_stats["brecha_mensual_anual_clp"]
        ) + gap_stats["recuperacion_pedidos_mes_clp"]

        # Más liberación de atención en mostrador durante el peak 10:00-13:00 (+2.5% conversión presencial en verano)
        upside_meson = est_base * (0.025 if es_verano else 0.012)

        ventas_base.append(round(est_base, 0))
        ventas_mejora.append(round(est_base + upside_digital + upside_meson, 0))

    proyeccion_df = pd.DataFrame(
        {
            "periodo": periodos_futuros,
            "ventas_base_clp": ventas_base,
            "ventas_con_mejora_clp": ventas_mejora,
        }
    )

    oportunidades = [
        {
            "titulo": "Respuesta ≤ 15 min en WhatsApp e Instagram (Temporada Verano)",
            "area": "Ventas Digitales (Sintético)",
            "impacto_mensual_clp": gap_stats["brecha_mensual_verano_clp"],
            "prioridad": "Alta",
            "descripcion": (
                f"Subir conversión digital al estándar de respuesta rápida captura ~{format_clp(gap_stats['brecha_mensual_verano_clp'])}/mes "
                f"en verano ({format_clp(gap_stats['brecha_mensual_anual_clp'])}/mes promedio anual)."
            ),
        },
        {
            "titulo": "Descongestión del mesón en franja crítica (10:00 a 13:00 hrs)",
            "area": "Operaciones de Tienda + Encargos",
            "impacto_mensual_clp": round(max(ventas_base) * 0.022, 0),
            "prioridad": "Alta",
            "descripcion": (
                "Separar la preparación/entrega de encargos del mesón agiliza la fila en meses donde las boletas se duplican (>10.000/mes)."
            ),
        },
        {
            "titulo": "Confirmación y abono digital de encargos",
            "area": "Gestión de Pedidos (Sintético)",
            "impacto_mensual_clp": round(gap_stats["recuperacion_pedidos_mes_clp"] * 1.4, 0),
            "prioridad": "Media",
            "descripcion": (
                "Reducir el 8,0% de pedidos cancelados o no retirados mediante recordatorio automático y pago anticipado."
            ),
        },
    ]

    return {
        "proyeccion": proyeccion_df,
        "historico_mensual": completos,
        "oportunidades": oportunidades,
        "tendencia": "Fuerte alza estacional de verano (Ene–Feb duplica ventas)",
    }


def _fallback_simulate_scenarios(
    datasets: dict[str, Any],
    costo_contratacion_clp: float = 680000.0,
    margen_bruto_pct: float = 60.0,
    aplica_subsidio: bool = True,
    modo_temporada: str = "Temporada Alta Verano (Dic - Feb)",
) -> dict[str, Any]:
    ventas = datasets["ventas"]
    consultas = datasets.get("consultas", pd.DataFrame())
    pedidos = datasets.get("pedidos", pd.DataFrame())

    mensual = _compute_monthly_sales(ventas)
    completos = mensual[mensual["dias_abiertos"] >= 15]
    if completos.empty:
        completos = mensual

    gap_stats = _estimate_digital_gap_stats(consultas, pedidos)
    es_verano = "Verano" in modo_temporada

    verano_hist = completos[completos["periodo"].str[-2:].isin(["01", "02"])]
    ventas_ref = (
        float(verano_hist["ventas_clp"].mean())
        if (es_verano and not verano_hist.empty)
        else float(completos["ventas_clp"].mean())
    )

    venta_digital_potencial = (
        gap_stats["brecha_mensual_verano_clp"] if es_verano else gap_stats["brecha_mensual_anual_clp"]
    ) + gap_stats["recuperacion_pedidos_mes_clp"]

    # Descongestión de fila en horario punta 10:00-13:00 y venta sugerida de packs/encargos
    venta_meson_descongestion = ventas_ref * (0.025 if es_verano else 0.012)

    margen = max(min(margen_bruto_pct / 100.0, 0.85), 0.20)
    subsidio = round(min(costo_contratacion_clp * 0.15, 115000.0), 0) if aplica_subsidio else 0.0
    costo_neto = max(costo_contratacion_clp - subsidio, 1.0)

    factores = {
        "pesimista": (0.45, 0.35),
        "moderado": (0.75, 0.65),
        "optimista": (0.95, 1.00),
    }
    escenarios: dict[str, dict[str, float]] = {}
    for nombre, (f_dig, f_mes) in factores.items():
        ventas_extra_brutas = venta_digital_potencial * f_dig + venta_meson_descongestion * f_mes
        margen_incremental = round(ventas_extra_brutas * margen, 0)
        ahorro_merma_y_tiempo = round(gap_stats["recuperacion_pedidos_mes_clp"] * f_dig, 0)
        retorno_total = margen_incremental + ahorro_merma_y_tiempo
        beneficio_neto = round(retorno_total - costo_neto, 0)
        roi_pct = round((beneficio_neto / costo_neto) * 100.0, 1)
        payback = round(costo_neto / max(retorno_total, 1.0), 1)
        escenarios[nombre] = {
            "ventas_extra_brutas_clp": round(ventas_extra_brutas, 0),
            "ingreso_adicional_clp": margen_incremental,
            "ahorro_operativo_clp": ahorro_merma_y_tiempo,
            "beneficio_neto_clp": beneficio_neto,
            "roi_pct": roi_pct,
            "payback_meses": payback,
        }

    mod = escenarios["moderado"]
    if mod["beneficio_neto_clp"] > 0:
        veredicto = (
            f"Viable en {modo_temporada}: deja un beneficio neto estimado de "
            f"{format_clp(mod['beneficio_neto_clp'])}/mes (ROI {mod['roi_pct']}%) bajo supuesto de margen bruto {margen_bruto_pct:.0f}%."
        )
    else:
        veredicto = (
            "Para este nivel de costo/margen en meses bajos conviene contratar en formato Media Jornada (bloque peak 09:30–14:00) "
            "y pasar a Jornada Completa en temporada alta (Dic–Mar)."
        )

    return {
        "costo_neto_mensual_clp": round(costo_neto, 0),
        "subsidio_estimado_clp": subsidio,
        "margen_supuesto_pct": margen_bruto_pct,
        "modo_temporada": modo_temporada,
        "escenarios": escenarios,
        "recomendacion_financiera": veredicto,
    }


def _fallback_recommend_youth_profile(
    diagnostico: dict[str, Any],
    prediccion: dict[str, Any],
    presupuesto_clp: float | None = 680000.0,
) -> dict[str, Any]:
    kpis = diagnostico.get("kpis", {})
    sin_resp = kpis.get("tasa_sin_respuesta_pct", 21.9)
    ticket_dig = kpis.get("ticket_digital_clp", 9191)
    ticket_mes = kpis.get("ticket_meson_clp", 4074)

    es_jornada_completa = (presupuesto_clp or 680000.0) >= 580000.0
    modalidad = (
        "Jornada Completa Temporada Alta (Dic–Mar, turnos focalizados en peak 09:30–14:00 y cierre tarde)"
        if es_jornada_completa
        else "Media Jornada (20–30 hrs/sem en franja crítica 09:30–14:00 y fines de semana)"
    )
    sueldo_liq = int(round((presupuesto_clp or 680000.0) * 0.84, -3))
    rango_str = f"{format_clp(max(sueldo_liq - 40000, 380000))} - {format_clp(sueldo_liq + 50000)} líquido mensual (Supuesto configurable)"

    cargo = "Asistente Junior de Ventas Digitales y Gestión de Encargos"
    formacion = (
        "Joven 18 a 29 años — Egresado/a o estudiante de Técnico en Administración, Gastronomía/Comercio o Marketing Digital "
        "(Litoral Central: El Quisco, Algarrobo, El Tabo, San Antonio)"
    )
    skills = [
        "Atención ágil por WhatsApp Business (60% del flujo) e Instagram (25%) con meta de respuesta ≤ 15 min",
        "Organización de comandas/encargos con hora de retiro y confirmación de pago/abono",
        "Manejo básico de planillas (Excel / Google Sheets) para stock diario de panadería, bollería y pastelería",
        "Trato cordial en punto de entrega rápida para clientes locales y veraneantes",
    ]
    tareas = [
        "Semana 1-2 (Diciembre): Configurar catálogo y respuestas rápidas en WhatsApp Business antes del peak de enero.",
        "Mes 1 (Enero): Cubrir 100% de consultas en horario crítico (10:00–13:00 y tarde), bajando mensajes sin responder (<5%).",
        "Mes 2-3 (Febrero-Marzo): Implementar confirmación previa en encargos sobre $10.000 para reducir a la mitad pedidos no retirados.",
    ]

    justificacion = (
        f"Los datos muestran que el {sin_resp}% de las consultas digitales quedan sin responder porque coinciden con el "
        f"colapso del mesón (10:00–13:00 hrs), pese a que cada encargo digital promedia {format_clp(ticket_dig)} "
        f"(vs {format_clp(ticket_mes)} en mostrador). Un perfil joven nativo digital resuelve exactamente ese cuello de botella "
        f"justo antes de que las ventas se dupliquen en enero y febrero."
    )

    aviso = (
        f"📢 SE BUSCA TALENTO JUVENIL — {cargo.upper()}\n"
        f"Ubicación: Litoral Central (El Quisco / Algarrobo)\n"
        f"Modalidad: {modalidad}\n"
        f"Renta referencial: {rango_str} (postulable a Subsidio Empleo Joven SENCE)\n"
        f"Perfil: {formacion} — ¡No exigimos años de experiencia previa!\n\n"
        f"Tu misión en el equipo:\n"
        + "\n".join(f"- {t}" for t in tareas)
        + "\n\nQué buscamos:\n"
        + "\n".join(f"- {s}" for s in skills)
        + "\n\n¡Súmate esta temporada y lidera el canal digital de una panadería-pastelería en pleno crecimiento!"
    )

    return {
        "cargo": cargo,
        "modalidad": modalidad,
        "rango_sueldo_clp": rango_str,
        "formacion_sugerida": formacion,
        "habilidades_clave": skills,
        "tareas_impacto_90_dias": tareas,
        "justificacion_match": justificacion,
        "aviso_laboral_texto": aviso,
    }


# =====================================================================
# CONECTORES RESILIENTES CON src/ (TRY/EXCEPT + FALLBACKS)
# =====================================================================

def _call_src_function(module_name: str, func_name: str, *args: Any, **kwargs: Any) -> tuple[bool, Any]:
    try:
        mod = importlib.import_module(f"src.{module_name}")
        fn = getattr(mod, func_name)
        return True, fn(*args, **kwargs)
    except Exception:
        return False, None


def safe_load_data(ventas_file: Any = None, dataset_key: str = "panaderia") -> tuple[dict[str, Any], bool]:
    if ventas_file is None and dataset_key != "panaderia":
        return _fallback_load_data(None, dataset_key=dataset_key), False
    ok, res = _call_src_function("data_manager", "load_data", ventas_file)
    if ok:
        if isinstance(res, dict) and isinstance(res.get("ventas"), pd.DataFrame) and not res["ventas"].empty:
            fallback_bundle = _fallback_load_data(None, dataset_key=dataset_key) if ventas_file is None else _fallback_load_data(ventas_file)
            merged = {**fallback_bundle, **res}
            merged["ventas"] = _normalize_ventas_df(merged["ventas"])
            return merged, True
        if isinstance(res, pd.DataFrame) and not res.empty:
            fallback_bundle = _fallback_load_data(None, dataset_key=dataset_key) if ventas_file is None else _fallback_load_data(ventas_file)
            fallback_bundle["ventas"] = _normalize_ventas_df(res)
            return fallback_bundle, True
    try:
        return _fallback_load_data(ventas_file, dataset_key=dataset_key), False
    except Exception:
        return {
            "dataset_key": dataset_key,
            "ventas": _minimal_ventas_fallback(),
            "consultas": pd.DataFrame(),
            "pedidos": pd.DataFrame(),
            "clientes": pd.DataFrame(),
            "usa_sinteticos": False,
        }, False


def safe_get_diagnostics(datasets: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    fallback = _fallback_get_diagnostics(datasets)
    ok, res = _call_src_function("analytics", "get_diagnostics", datasets)
    if ok and isinstance(res, dict) and "kpis" in res:
        merged = {**fallback, **res}
        merged["kpis"] = {**fallback["kpis"], **res.get("kpis", {})}
        merged["series"] = {**fallback["series"], **res.get("series", {})}
        return merged, True
    return fallback, False


def safe_predict_growth(datasets: dict[str, Any], meses_horizonte: int = 4) -> tuple[dict[str, Any], bool]:
    fallback = _fallback_predict_growth(datasets, meses_horizonte=meses_horizonte)
    ok, res = _call_src_function("prediction", "predict_growth", datasets, meses_horizonte)
    if ok and isinstance(res, dict) and isinstance(res.get("proyeccion"), pd.DataFrame):
        return {**fallback, **res}, True
    return fallback, False


def safe_simulate_scenarios(
    datasets: dict[str, Any],
    costo_contratacion_clp: float = 680000.0,
    margen_bruto_pct: float = 60.0,
    aplica_subsidio: bool = True,
    modo_temporada: str = "Temporada Alta Verano (Dic - Feb)",
) -> tuple[dict[str, Any], bool]:
    fallback = _fallback_simulate_scenarios(
        datasets,
        costo_contratacion_clp=costo_contratacion_clp,
        margen_bruto_pct=margen_bruto_pct,
        aplica_subsidio=aplica_subsidio,
        modo_temporada=modo_temporada,
    )
    ok, res = _call_src_function(
        "simulator",
        "simulate_scenarios",
        datasets,
        costo_contratacion_clp,
        margen_bruto_pct,
        aplica_subsidio,
        modo_temporada,
    )
    if ok and isinstance(res, dict) and "escenarios" in res:
        return {**fallback, **res}, True
    return fallback, False


def safe_recommend_profile(
    diagnostico: dict[str, Any],
    prediccion: dict[str, Any],
    presupuesto_clp: float | None = 680000.0,
) -> tuple[dict[str, Any], bool]:
    fallback = _fallback_recommend_youth_profile(diagnostico, prediccion, presupuesto_clp=presupuesto_clp)
    ok, res = _call_src_function("recommender", "recommend_youth_profile", diagnostico, prediccion, presupuesto_clp)
    if ok and isinstance(res, dict) and "cargo" in res:
        return {**fallback, **res}, True
    return fallback, False


def run_full_pipeline(
    file_or_path: Any = None,
    meses_horizonte: int = 4,
    costo_contratacion_clp: float = 680000.0,
    margen_bruto_pct: float = 60.0,
    aplica_subsidio: bool = True,
    modo_temporada: str = "Temporada Alta Verano (Dic - Feb)",
    dataset_key: str = "panaderia",
) -> dict[str, Any]:
    """Ejecuta el pipeline completo de punta a punta con resiliencia ante fallos."""
    datasets, st_data = safe_load_data(file_or_path, dataset_key=dataset_key)
    diagnostico, st_ana = safe_get_diagnostics(datasets)
    prediccion, st_pred = safe_predict_growth(datasets, meses_horizonte=meses_horizonte)
    simulacion, st_sim = safe_simulate_scenarios(
        datasets,
        costo_contratacion_clp=costo_contratacion_clp,
        margen_bruto_pct=margen_bruto_pct,
        aplica_subsidio=aplica_subsidio,
        modo_temporada=modo_temporada,
    )
    perfil, st_rec = safe_recommend_profile(
        diagnostico,
        prediccion,
        presupuesto_clp=costo_contratacion_clp,
    )
    return {
        "datasets": datasets,
        "df": datasets["ventas"],
        "diagnostico": diagnostico,
        "prediccion": prediccion,
        "simulacion": simulacion,
        "perfil": perfil,
        "module_status": {
            "data_manager": st_data,
            "analytics": st_ana,
            "prediction": st_pred,
            "simulator": st_sim,
            "recommender": st_rec,
        },
    }


# =====================================================================
# INTERFAZ WEB STREAMLIT (MVP IMPULSO PYME)
# =====================================================================

def _build_export_summary(
    diagnostico: dict[str, Any],
    simulacion: dict[str, Any],
    perfil: dict[str, Any],
) -> str:
    kpis = diagnostico["kpis"]
    mod = simulacion["escenarios"]["moderado"]
    return (
        "# RESUMEN EJECUTIVO — IMPULSO PYME\n\n"
        "> Nota metodológica: Ventas basadas en boletas (`data/ventas.csv`). Métricas de consultas, pedidos, clientes "
        "y parámetros de margen/sueldo corresponden a datos sintéticos y supuestos configurables de simulación.\n\n"
        "## 1. Diagnóstico Operativo\n"
        f"- Estado general: {diagnostico['resumen_estado']}\n"
        f"- Ventas mensuales promedio: {format_clp(kpis['ventas_mensuales_prom'])}\n"
        f"- Ticket promedio mesón: {format_clp(kpis['ticket_meson_clp'])} | Ticket encargo digital (Sintético): {format_clp(kpis['ticket_digital_clp'])}\n"
        f"- Consultas digitales sin responder (Sintético): {kpis['tasa_sin_respuesta_pct']}%\n"
        f"- Cuello de botella principal: {diagnostico['cuello_botella']}\n\n"
        f"## 2. Evaluación Económica ({simulacion['modo_temporada']} — Escenario Moderado)\n"
        f"- Supuesto margen bruto aplicado: {simulacion['margen_supuesto_pct']:.0f}%\n"
        f"- Costo mensual neto contratación: {format_clp(simulacion['costo_neto_mensual_clp'])}\n"
        f"- Beneficio neto mensual estimado: {format_clp(mod['beneficio_neto_clp'])}\n"
        f"- ROI estimado: {mod['roi_pct']}% | Payback: {mod['payback_meses']} meses\n"
        f"- Conclusión: {simulacion['recomendacion_financiera']}\n\n"
        "## 3. Aviso Laboral Listo para Publicar\n\n"
        f"{perfil['aviso_laboral_texto']}\n"
    )


def main() -> None:
    st.set_page_config(
        page_title="Impulso Pyme | Inteligencia y Talento Joven",
        page_icon="🥐",
        layout="wide",
    )

    with st.sidebar:
        st.title("🥐 Impulso Pyme")
        st.caption("Caso Demo: Panadería y Pastelería Litoral Central (corte al 13-12-2026).")
        st.divider()

        st.subheader("📂 Fuente de datos")
        modo_datos = st.radio(
            "Origen de datos:",
            options=[
                "🥐 Panadería (Demo)",
                "🍕 Pizzería (Demo)",
                "🎁 Tienda de Regalos (Demo)",
                "Subir CSV propio (ventas.csv)",
            ],
            index=0,
        )

        dataset_map = {
            "🥐 Panadería (Demo)": "panaderia",
            "🍕 Pizzería (Demo)": "pizzeria",
            "🎁 Tienda de Regalos (Demo)": "tienda_regalos",
        }
        dataset_key = dataset_map.get(modo_datos, "panaderia")

        uploaded_file = None
        if modo_datos == "Subir CSV propio (ventas.csv)":
            uploaded_file = st.file_uploader("Sube tu archivo de boletas CSV", type=["csv"])
            if uploaded_file is None:
                st.info("Usando data/panaderia/ventas.csv mientras cargas un archivo propio.")

        st.divider()
        st.subheader("⚙️ Supuestos configurables")
        st.caption("El CSV de ventas no incluye costos ni sueldos; configúralos aquí:")
        modo_temporada = st.selectbox(
            "Escenario temporal a evaluar",
            options=["Temporada Alta Verano (Dic - Feb)", "Promedio Anual"],
            index=0,
        )
        meses_horizonte = st.select_slider("Horizonte de pronóstico (meses)", options=[3, 4, 6], value=4)
        margen_bruto_pct = float(
            st.slider("Supuesto margen bruto panadería (%)", min_value=40, max_value=75, value=60, step=5)
        )
        costo_contratacion = float(
            st.slider(
                "Supuesto costo empresa mensual joven (CLP)",
                min_value=400000,
                max_value=1100000,
                value=680000,
                step=20000,
            )
        )
        aplica_subsidio = st.checkbox("Aplicar Subsidio Empleo Joven (SENCE ref.)", value=True)

    resultado = run_full_pipeline(
        file_or_path=uploaded_file,
        meses_horizonte=meses_horizonte,
        costo_contratacion_clp=costo_contratacion,
        margen_bruto_pct=margen_bruto_pct,
        aplica_subsidio=aplica_subsidio,
        modo_temporada=modo_temporada,
        dataset_key=dataset_key,
    )
    datasets = resultado["datasets"]
    diagnostico = resultado["diagnostico"]
    prediccion = resultado["prediccion"]
    simulacion = resultado["simulacion"]
    perfil = resultado["perfil"]
    module_status = resultado["module_status"]

    with st.sidebar:
        with st.expander("🔌 Estado de integración (src/)", expanded=False):
            for mod_name, is_live in module_status.items():
                badge = "🟢 src conectado" if is_live else "🟡 fallback integrado"
                st.write(f"**{mod_name}**: {badge}")

    st.title("Impulso Pyme: Diagnóstico Operativo y Empleabilidad Joven")
    st.caption(
        "📊 **Transparencia de datos:** Boletas históricas desde `data/ventas.csv` (105.855 boletas, jun 2025 – 13 dic 2026). "
        "Canales digitales (`consultas.csv`, `pedidos.csv`, `clientes.csv`) son **datos sintéticos** y costos/márgenes son **supuestos configurables**."
    )

    tab1, tab2, tab3, tab4 = st.tabs(
        [
            "1️⃣ Datos y Diagnóstico",
            "2️⃣ Predicción y Oportunidades",
            "3️⃣ Simulador Económico",
            "4️⃣ Perfil Juvenil Recomendado",
        ]
    )

    # =================================================================
    # PASO 1: DATOS Y DIAGNÓSTICO
    # =================================================================
    with tab1:
        kpis = diagnostico["kpis"]
        series = diagnostico["series"]

        c1, c2, c3, c4 = st.columns(4)
        c1.metric(
            "Ventas Mensuales Prom.",
            format_clp(kpis["ventas_mensuales_prom"]),
            f"{kpis['boletas_totales']:,} boletas totales".replace(",", "."),
        )
        c2.metric(
            "Ticket Encargo vs Mesón",
            format_clp(kpis["ticket_digital_clp"]),
            f"vs {format_clp(kpis['ticket_meson_clp'])} mesón (Sintético)",
        )
        c3.metric(
            "Consultas Sin Responder",
            f"{kpis['tasa_sin_respuesta_pct']:.1f}%",
            f"Mediana resp: {kpis['mediana_respuesta_min']:.0f} min (Sintético)",
            delta_color="inverse",
        )
        c4.metric(
            "Conversión ≤ 15m vs > 4h",
            f"{kpis['conversion_rapida_pct']:.1f}%",
            f"Cae a {kpis['conversion_lenta_pct']:.1f}% con demora (Sintético)",
        )

        col_left, col_right = st.columns(2)

        with col_left:
            mensual_df = series["ventas_mensuales"]
            fig_mes = go.Figure()
            fig_mes.add_trace(
                go.Bar(
                    x=mensual_df["periodo"],
                    y=mensual_df["ventas_clp"],
                    name="Ventas Mensuales (CLP)",
                    marker_color=[
                        "#F59E0B" if p[-2:] in ("01", "02") else "#2563EB" for p in mensual_df["periodo"]
                    ],
                )
            )
            fig_mes.update_layout(
                title="Ventas Mensuales por Boleta — Peak de Verano en Naranja (ventas.csv)",
                height=360,
                margin=dict(l=20, r=20, t=45, b=20),
            )
            st.plotly_chart(fig_mes, use_container_width=True)

        with col_right:
            sat_df = series["saturacion_horaria"]
            fig_sat = make_subplots(specs=[[{"secondary_y": True}]])
            fig_sat.add_trace(
                go.Bar(
                    x=sat_df["hora_num"] + ":00",
                    y=sat_df["boletas_meson_dia"],
                    name="Boletas Mesón / Día (ventas.csv)",
                    marker_color="#94A3B8",
                ),
                secondary_y=False,
            )
            if datasets.get("usa_sinteticos"):
                fig_sat.add_trace(
                    go.Scatter(
                        x=sat_df["hora_num"] + ":00",
                        y=sat_df["pct_sin_respuesta"],
                        mode="lines+markers",
                        name="% Consultas Sin Respuesta (Sintético)",
                        line=dict(color="#DC2626", width=3),
                    ),
                    secondary_y=True,
                )
            fig_sat.update_layout(
                title="Cuello de Botella Horario: Colapso en Mesón vs Fuga en WhatsApp/IG",
                height=360,
                margin=dict(l=20, r=20, t=45, b=20),
                legend=dict(orientation="h", y=1.14),
            )
            fig_sat.update_yaxes(title_text="Boletas / día", secondary_y=False)
            fig_sat.update_yaxes(title_text="% Sin responder", secondary_y=True)
            st.plotly_chart(fig_sat, use_container_width=True)

        col_al, col_cat = st.columns([3, 2])
        with col_al:
            st.subheader("🩺 Hallazgos Operativos Clave")
            st.info(f"**Diagnóstico:** {diagnostico['resumen_estado']}")
            for alerta in diagnostico["alertas"]:
                st.warning(alerta)

        with col_cat:
            cat_df = series["categorias"]
            fig_cat = go.Figure(
                go.Bar(
                    x=cat_df["participacion_pct"],
                    y=cat_df["categoria"],
                    orientation="h",
                    marker_color="#0EA5E9",
                    text=[f"{p:.1f}%" for p in cat_df["participacion_pct"]],
                    textposition="auto",
                )
            )
            fig_cat.update_layout(
                title="Mix de Ventas por Categoría (%)",
                yaxis=dict(autorange="reversed"),
                height=290,
                margin=dict(l=20, r=20, t=40, b=20),
            )
            st.plotly_chart(fig_cat, use_container_width=True)

        with st.expander("📋 Vista previa de tablas cargadas (ventas.csv y sintéticos)"):
            st.markdown("**Muestra de `ventas.csv` (primeras 100 filas):**")
            st.dataframe(datasets["ventas"].head(100), use_container_width=True)
            if datasets.get("usa_sinteticos"):
                st.markdown("**Conversión según demora de respuesta (`consultas.csv` — Sintético):**")
                st.dataframe(series["conversion_por_demora"], use_container_width=True)

    # =================================================================
    # PASO 2: PREDICCIÓN Y OPORTUNIDADES
    # =================================================================
    with tab2:
        proy_df = prediccion["proyeccion"]
        hist_df = prediccion["historico_mensual"]
        st.subheader(f"Pronóstico Estacional próximos {meses_horizonte} meses — {prediccion['tendencia']}")
        st.caption(
            "Proyección generada desde el historial hasta nov/dic 2026 (sin exponer `ventas_futuro.csv`, reservado para validación offline)."
        )

        fig_pred = go.Figure()
        fig_pred.add_trace(
            go.Scatter(
                x=hist_df["periodo"],
                y=hist_df["ventas_clp"],
                mode="lines+markers",
                name="Histórico Mensual Cerrado (ventas.csv)",
                line=dict(color="#1E293B", width=3),
            )
        )
        fig_pred.add_trace(
            go.Scatter(
                x=proy_df["periodo"],
                y=proy_df["ventas_base_clp"],
                mode="lines+markers",
                name="Pronóstico Base Estacional",
                line=dict(color="#64748B", width=2, dash="dash"),
            )
        )
        fig_pred.add_trace(
            go.Scatter(
                x=proy_df["periodo"],
                y=proy_df["ventas_con_mejora_clp"],
                mode="lines+markers",
                name="Pronóstico + Captura Digital con Talento Joven",
                line=dict(color="#16A34A", width=3),
            )
        )
        fig_pred.update_layout(
            title="Proyección de Ventas hacia Temporada de Verano (CLP)",
            height=380,
            margin=dict(l=20, r=20, t=45, b=20),
            legend=dict(orientation="h", y=1.12),
        )
        st.plotly_chart(fig_pred, use_container_width=True)

        st.subheader("🎯 Oportunidades Cuantificadas")
        cols_op = st.columns(max(len(prediccion["oportunidades"]), 1))
        for idx, op in enumerate(prediccion["oportunidades"]):
            with cols_op[idx]:
                st.markdown(f"#### {op['titulo']}")
                st.caption(f"Fuente: **{op['area']}** | Prioridad: **{op['prioridad']}**")
                st.metric("Ventas brutas recuperables / mes", format_clp(op["impacto_mensual_clp"]))
                st.write(op["descripcion"])

    # =================================================================
    # PASO 3: SIMULADOR ECONÓMICO
    # =================================================================
    with tab3:
        st.subheader(f"Simulación Financiera — {simulacion['modo_temporada']}")
        st.caption(
            f"Supuestos activos (configurables en barra lateral): Margen bruto **{simulacion['margen_supuesto_pct']:.0f}%** "
            f"| Costo empresa **{format_clp(costo_contratacion)}**."
        )

        sc1, sc2 = st.columns(2)
        sc1.metric("Costo Empresa Neto Mensual", format_clp(simulacion["costo_neto_mensual_clp"]))
        sc2.metric(
            "Subsidio Empleo Joven Estimado",
            format_clp(simulacion["subsidio_estimado_clp"]),
            "Aplicado" if aplica_subsidio else "No aplicado",
        )

        escenarios = simulacion["escenarios"]
        orden = [
            ("pesimista", "🌧️ Escenario Pesimista"),
            ("moderado", "⚖️ Escenario Moderado"),
            ("optimista", "🚀 Escenario Optimista"),
        ]
        ecols = st.columns(3)
        for col, (key, titulo) in zip(ecols, orden):
            datos_esc = escenarios[key]
            with col:
                st.markdown(f"#### {titulo}")
                st.metric(
                    "Beneficio Neto / Mes",
                    format_clp(datos_esc["beneficio_neto_clp"]),
                    f"ROI {datos_esc['roi_pct']:+.1f}%",
                )
                st.write(f"- **Margen por nuevas ventas:** {format_clp(datos_esc['ingreso_adicional_clp'])}")
                st.write(f"- **Recuperación encargos perdidos:** {format_clp(datos_esc['ahorro_operativo_clp'])}")
                st.write(f"- **Payback estimado:** {datos_esc['payback_meses']} meses")

        nombres_esc = ["Pesimista", "Moderado", "Optimista"]
        claves_esc = ["pesimista", "moderado", "optimista"]
        fig_sim = go.Figure()
        fig_sim.add_trace(
            go.Bar(
                x=nombres_esc,
                y=[simulacion["costo_neto_mensual_clp"]] * 3,
                name="Costo Neto Contratación (Supuesto)",
                marker_color="#EF4444",
            )
        )
        fig_sim.add_trace(
            go.Bar(
                x=nombres_esc,
                y=[
                    escenarios[k]["ingreso_adicional_clp"] + escenarios[k]["ahorro_operativo_clp"]
                    for k in claves_esc
                ],
                name="Retorno de Margen Generado (Sintético + Estacional)",
                marker_color="#10B981",
            )
        )
        fig_sim.update_layout(
            title="Costo Neto vs Retorno Mensual por Escenario (CLP)",
            barmode="group",
            height=340,
            margin=dict(l=20, r=20, t=45, b=20),
            legend=dict(orientation="h", y=1.12),
        )
        st.plotly_chart(fig_sim, use_container_width=True)
        st.success(f"**Recomendación financiera:** {simulacion['recomendacion_financiera']}")

    # =================================================================
    # PASO 4: PERFIL JUVENIL RECOMENDADO Y EXPORTACIÓN
    # =================================================================
    with tab4:
        st.subheader(f"👩‍💼 Perfil Recomendado: {perfil['cargo']}")
        st.info(perfil["justificacion_match"])

        p1, p2 = st.columns(2)
        with p1:
            st.markdown("**📌 Condiciones sugeridas**")
            st.write(f"- **Modalidad:** {perfil['modalidad']}")
            st.write(f"- **Renta referencial:** {perfil['rango_sueldo_clp']}")
            st.write(f"- **Perfil y zona:** {perfil['formacion_sugerida']}")

            st.markdown("**🛠️ Habilidades clave**")
            for hab in perfil["habilidades_clave"]:
                st.write(f"- {hab}")

        with p2:
            st.markdown("**🏁 Plan de impacto en temporada (primeros 90 días)**")
            for meta in perfil["tareas_impacto_90_dias"]:
                st.write(f"✅ {meta}")

        st.divider()
        st.subheader("📋 Aviso Laboral y Resumen Listo para Copiar / Exportar")
        st.caption("Haz clic en el botón de copiar (arriba a la derecha del bloque) o descarga el informe completo en Markdown.")
        st.code(perfil["aviso_laboral_texto"], language="markdown")

        resumen_exportable = _build_export_summary(diagnostico, simulacion, perfil)
        st.download_button(
            label="📥 Descargar Resumen Ejecutivo + Aviso Laboral (.md)",
            data=resumen_exportable.encode("utf-8"),
            file_name="resumen_y_aviso_impulso_pyme.md",
            mime="text/markdown",
            type="primary",
        )


if __name__ == "__main__":
    main()
