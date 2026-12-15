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
