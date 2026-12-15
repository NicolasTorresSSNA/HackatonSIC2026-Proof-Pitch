import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

features = [
    "day_of_week",
    "month",
    "day_of_month",
    "is_weekend",
    "year_sin",
    "year_cos"
]


def create_features(data):

    data = data.copy()

    data["date"] = pd.to_datetime(data["date"])

    data["day_of_week"] = data["date"].dt.dayofweek
    data["month"] = data["date"].dt.month
    data["day_of_year"] = data["date"].dt.dayofyear
    data["day_of_month"] = data["date"].dt.day

    data["is_weekend"] = (
        data["day_of_week"] >= 5
    ).astype(int)

    # Representación cíclica de la estacionalidad anual
    data["year_sin"] = np.sin(
        2 * np.pi * data["day_of_year"] / 365.25
    )

    data["year_cos"] = np.cos(
        2 * np.pi * data["day_of_year"] / 365.25
    )

    return data
def evaluate_model(y_true, y_pred):

    y_true = np.asarray(y_true)
    y_pred = np.asarray(y_pred)

    total = np.abs(y_true).sum()

    return {
        "MAE": mean_absolute_error(
            y_true, y_pred
        ),

        "RMSE": np.sqrt(
            mean_squared_error(y_true, y_pred)
        ),

        "WAPE (%)": (
            100 * np.abs(y_true - y_pred).sum() / total
            if total > 0 else np.nan
        ),

        "R2": r2_score(y_true, y_pred)
    }
def forecast_sales(model, last_date, days=30):

    dates = pd.date_range(
        start=pd.Timestamp(last_date) + pd.Timedelta(days=1),
        periods=days,
        freq="D"
    )

    forecast = create_features(
        pd.DataFrame({"date": dates})
    )

    forecast["prediction"] = np.maximum(
        model.predict(forecast[features]),
        0
    )

    return forecast[["date", "prediction"]]

def train_model(daily):
    data = create_features(daily[["date", "sales"]]).sort_values("date")
    model = RandomForestRegressor(n_estimators=200, max_depth=8, min_samples_leaf=5, random_state=42, n_jobs=-1)
    return model.fit(data[features], data["sales"])


def predict_growth(datasets, meses_horizonte=4):
    """Pronóstico RF; escenario de mejora separado y explícitamente hipotético."""
    from .analytics import get_diagnostics
    ventas = datasets['ventas'].copy()
    ventas['fecha'] = pd.to_datetime(ventas['fecha']).dt.normalize()
    daily = ventas.groupby('fecha')['total'].sum().asfreq('D', fill_value=0).rename('sales').rename_axis('date').reset_index()
    last = daily['date'].max()
    first = last + pd.Timedelta(days=1)
    end = (first.to_period('M') + int(meses_horizonte) - 1).end_time.normalize()
    days = (end - last).days
    if len(daily) >= 30:
        forecast = forecast_sales(train_model(daily), last, days)
        method = 'Random Forest'
    else:
        forecast = pd.DataFrame({'date': pd.date_range(first, periods=days), 'prediction': daily['sales'].mean()})
        method = 'Promedio histórico (historial insuficiente para RF)'
    # Mes inicial parcial: combinar ventas conocidas y pronóstico restante.
    observed = daily[daily['date'].dt.to_period('M') == first.to_period('M')].rename(columns={'sales':'prediction'})
    combined = pd.concat([observed, forecast], ignore_index=True)
    base = combined.groupby(combined['date'].dt.strftime('%Y-%m'))['prediction'].sum()
    diag = get_diagnostics(datasets)
    schedules = diag.get('series', {}).get('monthly_schedules')
    # Escenario ilustrativo: 3 horas diarias, recuperación 80%; no efecto causal aprendido.
    potential = float(schedules.loc[schedules['duration']==3,'potential_revenue'].iloc[0]) if schedules is not None else 0.0
    uplift = potential * 0.8
    future_counts = forecast.groupby(forecast['date'].dt.strftime('%Y-%m')).size()
    proy = pd.DataFrame({'periodo':base.index, 'ventas_base_clp':base.values.round(0),
                         'ventas_con_mejora_clp':(base + uplift * future_counts / 30).values.round(0)})
    hist = daily[daily['date'].dt.to_period('M') < first.to_period('M')].copy()
    hist['periodo'] = hist['date'].dt.strftime('%Y-%m')
    hist = hist.groupby('periodo', as_index=False).agg(ventas_clp=('sales','sum'))
    return {'proyeccion':proy, 'historico_mensual':hist, 'tendencia':method + ' | mes inicial incluye ventas observadas',
            'pronostico_diario':forecast,
            'oportunidades':[
                {'titulo':'Recuperación de consultas en jornada de 3 horas','area':'Ventas digitales (sintético)', 'impacto_mensual_clp':uplift,'prioridad':'Alta','descripcion':'Escenario ilustrativo: 80% de recuperación, conversión y ticket de últimos 30 días. No es ganancia ni efecto causal.'},
                {'titulo':'Refuerzo en horarios de mayor demanda','area':'Operaciones','impacto_mensual_clp':0,'prioridad':'Media','descripcion':'Evaluar cobertura y costos con el simulador; no se suma un beneficio adicional sin evidencia.'}]}
