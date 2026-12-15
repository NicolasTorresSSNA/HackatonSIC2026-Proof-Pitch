import pandas as pd
import numpy as np
from pathlib import Path

def build_daily(ventas, consultas, pedidos):
    # 1. Agrupar ventas por día
    ventas_diarias = (
        ventas.groupby("fecha")
        .agg(
            sales=("total", "sum"),
            transactions=("venta_id", "nunique"),
            units_sold=("cantidad", "sum")
        )
    )

    # 2. Agrupar consultas por día
    consultas_diarias = (
        consultas.groupby("fecha")
        .agg(
            inquiries=("consulta_id", "count"),
            answered_inquiries=("respondida", "sum"),
            converted_inquiries=("termino_en_venta", "sum"),
            avg_response_time=("minutos_respuesta", "mean")
        )
    )

    # 3. Agrupar pedidos entregados
    pedidos_entregados = pedidos[
        pedidos["estado"] == "Entregado"
    ]

    pedidos_diarios = (
        pedidos_entregados.groupby("fecha")
        .agg(
            orders=("pedido_id", "count"),
            order_revenue=("monto", "sum")
        )
    )

    # 4. Crear calendario histórico completo
    calendar = pd.date_range(
        start=ventas["fecha"].min(),
        end=ventas["fecha"].max(),
        freq="D"
    )

    # 5. Integrar todas las tablas
    df = pd.concat(
        [
            ventas_diarias,
            consultas_diarias,
            pedidos_diarios
        ],
        axis=1
    ).reindex(calendar)

    df.index.name = "date"

    df = df.reset_index()

    # Completar variables de conteo e ingresos
    zero_columns = [
        "sales",
        "transactions",
        "units_sold",
        "inquiries",
        "answered_inquiries",
        "converted_inquiries",
        "orders",
        "order_revenue"
    ]

    df[zero_columns] = (
        df[zero_columns].fillna(0).astype(int)
    )

    # Identificador de la empresa
    df["business_id"] = "PYME_001"

    # Consultas sin responder
    df["unanswered_inquiries"] = (
        df["inquiries"] - df["answered_inquiries"]
    )

    # Ticket promedio general
    df["average_ticket"] = (
        df["sales"]
        .div(df["transactions"].replace(0, np.nan))
    )

    # Ticket promedio de pedidos entregados
    df["average_order_ticket"] = (
        df["order_revenue"]
        .div(df["orders"].replace(0, np.nan))
    )

    # Conversión de consultas respondidas
    df["conversion_rate"] = (
        df["converted_inquiries"]
        .div(df["answered_inquiries"].replace(0, np.nan))
    )

    # Tasa de consultas no respondidas
    df["unanswered_rate"] = (
        df["unanswered_inquiries"]
        .div(df["inquiries"].replace(0, np.nan))
    )
    return df

def calculate_kpis(df, days=30):

    data = df.copy()
    data["date"] = pd.to_datetime(data["date"])

    end = data["date"].max()

    current = data[
        data["date"] > end - pd.Timedelta(days=days)
    ]

    previous = data[
        (data["date"] <= end - pd.Timedelta(days=days))
        & (data["date"] > end - pd.Timedelta(days=2 * days))
    ]

    sales = current["sales"].sum()
    transactions = current["transactions"].sum()

    orders = current["orders"].sum()
    order_revenue = current["order_revenue"].sum()

    inquiries = current["inquiries"].sum()
    answered = current["answered_inquiries"].sum()
    unanswered = current["unanswered_inquiries"].sum()
    converted = current["converted_inquiries"].sum()

    previous_sales = previous["sales"].sum()

    kpis = {
        "sales": float(sales),
        "transactions": int(transactions),
        "orders": int(orders),

        "inquiries": int(inquiries),
        "answered_inquiries": int(answered),
        "unanswered_inquiries": int(unanswered),
        "converted_inquiries": int(converted),

        "average_ticket": (
            float(sales / transactions)
            if transactions > 0 else 0
        ),

        "average_order_ticket": (
            float(order_revenue / orders)
            if orders > 0 else 0
        ),

        "conversion_rate": (
            float(converted / answered)
            if answered > 0 else 0
        ),

        "unanswered_rate": (
            float(unanswered / inquiries)
            if inquiries > 0 else 0
        ),

        "sales_growth": (
            float(sales / previous_sales - 1)
            if previous_sales > 0 else None
        ),

        "avg_response_time": (
            float(
                (
                    current["avg_response_time"]
                    * current["answered_inquiries"]
                ).sum() / answered
            )
            if answered > 0 else None
        )
    }

    return kpis
def optimize_schedule(hourly, duration=3):

    if not 1 <= duration <= 15:
        raise ValueError("La duración debe estar entre 1 y 15 horas.")

    demand = hourly["unanswered"].reindex(
        range(8, 23),
        fill_value=0
    )

    total = demand.sum()
    scenarios = []

    for start in range(8, 24 - duration):

        end = start + duration

        covered = demand.loc[start:end - 1].sum()

        scenarios.append({
            "start": start,
            "end": end,
            "duration": duration,
            "covered": int(covered),
            "coverage": covered / total if total > 0 else 0
        })

    return (
        pd.DataFrame(scenarios)
        .sort_values("covered", ascending=False)
        .reset_index(drop=True)
    )

def prepare_consultations(consultas):
    consultas_eda = consultas.copy()


    dias = [
        "Lunes",
        "Martes",
        "Miércoles",
        "Jueves",
        "Viernes",
        "Sábado",
        "Domingo"
    ]

    for tabla in [consultas_eda]:

        tabla["hour"] = (
            tabla["hora"].str[:2].astype(int)
        )

        tabla["weekday"] = (
            tabla["fecha"].dt.dayofweek
        )

        tabla["day_name"] = (
            tabla["weekday"].map(dict(enumerate(dias)))
        )

        tabla["month"] = (
            tabla["fecha"].dt.month
        )

    consultas_eda["unanswered"] = (
        ~consultas_eda["respondida"]
    ).astype(int)
    return consultas_eda

def analyze_consultations(consultas_eda):
    hourly = (
        consultas_eda.groupby("hour")
        .agg(
            inquiries=("consulta_id", "count"),
            answered=("respondida", "sum"),
            unanswered=("unanswered", "sum"),
            converted=("termino_en_venta", "sum"),
            response_time=("minutos_respuesta", "mean")
        )
    )

    hourly["unanswered_rate"] = (
        hourly["unanswered"] / hourly["inquiries"]
    )

    heatmap = consultas_eda.pivot_table(
        index="day_name",
        columns="hour",
        values="unanswered",
        aggfunc="sum",
        fill_value=0
    )

    heatmap = heatmap.reindex(["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"])

    channel_analysis = (
        consultas_eda.groupby("canal")
        .agg(
            inquiries=("consulta_id", "count"),
            answered=("respondida", "sum"),
            unanswered=("unanswered", "sum"),
            converted=("termino_en_venta", "sum"),
            avg_response_time=("minutos_respuesta", "mean")
        )
    )

    channel_analysis["unanswered_rate"] = (
        channel_analysis["unanswered"]
        / channel_analysis["inquiries"]
    )

    channel_analysis["conversion_rate"] = (
        channel_analysis["converted"]
        / channel_analysis["answered"].replace(0, np.nan)
    )

    channel_analysis = channel_analysis.sort_values(
        "unanswered",
        ascending=False
    )

    respondidas = consultas_eda[
        consultas_eda["respondida"]
    ].copy()

    respondidas["response_group"] = pd.cut(
        respondidas["minutos_respuesta"],
        bins=[0, 15, 60, 240, np.inf],
        labels=[
            "Hasta 15 min",
            "15-60 min",
            "1-4 horas",
            "Más de 4 horas"
        ],
        include_lowest=True
    )

    response_analysis = (
        respondidas.groupby(
            "response_group",
            observed=True
        )
        .agg(
            inquiries=("consulta_id", "count"),
            converted=("termino_en_venta", "sum")
        )
    )

    response_analysis["conversion_rate"] = (
        response_analysis["converted"]
        / response_analysis["inquiries"]
    )
    return hourly, heatmap, channel_analysis, response_analysis

def monthly_scenarios(df, consultas_eda, kpis):
    end_date = df["date"].max()

    recent_consultations = consultas_eda[
        (consultas_eda["fecha"] > end_date - pd.Timedelta(days=30))
        & (consultas_eda["fecha"] <= end_date)
    ].copy()

    recent_hourly = (
        recent_consultations.groupby("hour")
        .agg(unanswered=("unanswered", "sum"))
    )

    monthly_schedules = pd.DataFrame([
        optimize_schedule(recent_hourly, duration=h).iloc[0]
        for h in range(1, 9)
    ]).reset_index(drop=True)

    monthly_schedules["potential_orders"] = (
        monthly_schedules["covered"]
        * kpis["conversion_rate"]
    )

    monthly_schedules["potential_revenue"] = (
        monthly_schedules["potential_orders"]
        * kpis["average_order_ticket"]
    )
    return monthly_schedules

def run_analysis(data_dir="data"):
    path = Path(data_dir)
    ventas, consultas, pedidos = [pd.read_csv(path / f"{name}.csv", parse_dates=["fecha"]) for name in ("ventas", "consultas", "pedidos")]
    df = build_daily(ventas, consultas, pedidos)
    kpis = calculate_kpis(df)
    prepared = prepare_consultations(consultas)
    hourly, heatmap, channels, response = analyze_consultations(prepared)
    return {"daily": df, "kpis": kpis, "hourly": hourly, "heatmap": heatmap, "channels": channels, "response": response, "monthly_schedules": monthly_scenarios(df, prepared, kpis)}


def get_diagnostics(datasets):
    """Adaptador Streamlit: indicadores históricos y escenarios recientes separados."""
    ventas = datasets['ventas'].copy()
    ventas['fecha'] = pd.to_datetime(ventas['fecha']).dt.normalize()
    consultas = datasets.get('consultas', pd.DataFrame()).copy()
    pedidos = datasets.get('pedidos', pd.DataFrame()).copy()
    if consultas.empty or pedidos.empty:
        return {'alertas': ['Sin datos digitales: no se puede estimar demanda no atendida.'],
                'cuello_botella': 'Sin diagnóstico digital disponible',
                'resumen_estado': 'Historial de ventas sin datos digitales'}
    for table in (consultas, pedidos):
        table['fecha'] = pd.to_datetime(table['fecha']).dt.normalize()
    consultas = consultas[consultas['fecha'] <= ventas['fecha'].max()].copy()
    pedidos = pedidos[pedidos['fecha'] <= ventas['fecha'].max()].copy()
    for col in ('respondida', 'termino_en_venta'):
        consultas[col] = consultas[col].astype(str).str.lower().eq('true')
    daily = build_daily(ventas, consultas, pedidos)
    recent = calculate_kpis(daily)
    prepared = prepare_consultations(consultas)
    hourly, heatmap, channels, response = analyze_consultations(prepared)
    schedules = monthly_scenarios(daily, prepared, recent)
    best = optimize_schedule(hourly, 3).iloc[0]
    weekly = []
    for day, group in prepared.groupby('day_name'):
        row = optimize_schedule(group.groupby('hour').agg(unanswered=('unanswered','sum')), 3).iloc[0].to_dict()
        weekly.append({'day': day, **row})
    weekly = pd.DataFrame(weekly).sort_values('covered', ascending=False)
    answered = consultas[consultas['respondida']]
    def rate(label):
        return float(response['conversion_rate'].get(label, 0) * 100)
    return {'kpis': {'tasa_sin_respuesta_pct': round(100 * prepared['unanswered'].mean(), 1),
                     'conversion_rapida_pct': round(rate('Hasta 15 min'), 1),
                     'conversion_lenta_pct': round(rate('Más de 4 horas'), 1),
                     'mediana_respuesta_min': float(answered['minutos_respuesta'].median())},
            'series': {'hourly_analysis': hourly, 'heatmap': heatmap, 'channel_analysis': channels,
                       'response_analysis': response, 'monthly_schedules': schedules, 'weekly_schedule': weekly},
            'kpis_30d': recent,
            'cuello_botella': f"Atención digital {int(best.start):02d}:00–{int(best.end):02d}:00",
            'resumen_estado': 'Diagnóstico de demanda digital histórica (datos sintéticos)',
            'alertas': [f"El bloque de 3 horas cubre {best.coverage:.1%} de consultas históricas no atendidas.",
                        f"Conversión observada: {rate('Hasta 15 min'):.1f}% hasta 15 min y {rate('Más de 4 horas'):.1f}% después de 4 h. Asociación, no causalidad.",
                        'La cobertura no garantiza recuperación ni rentabilidad.']}
