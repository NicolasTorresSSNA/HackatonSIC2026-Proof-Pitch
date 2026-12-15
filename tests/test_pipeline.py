from __future__ import annotations

import importlib
import io
from pathlib import Path

import pandas as pd

from app import VENTAS_COLUMNS, run_full_pipeline

BASE_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = BASE_DIR / "src"
DATA_DIR = BASE_DIR / "data"


def test_data_files_present() -> None:
    """Verifica que los CSV base del caso panadería estén en data/."""
    for filename in ("ventas.csv", "consultas.csv", "pedidos.csv", "clientes.csv"):
        assert (DATA_DIR / filename).exists(), f"Falta data/{filename}"


def test_full_pipeline_happy_path_bakery_data() -> None:
    """Valida el flujo completo con ventas.csv + tablas sintéticas y regla DATOS.md."""
    result = run_full_pipeline()

    datasets = result["datasets"]
    ventas = datasets["ventas"]
    assert isinstance(ventas, pd.DataFrame) and len(ventas) > 100000
    for col in VENTAS_COLUMNS:
        assert col in ventas.columns

    # Regla estricta DATOS.md: ventas_futuro.csv (> 2026-12-13) NO debe filtrarse como dato conocido
    assert str(ventas["fecha"].max()) <= "2026-12-13"
    assert datasets["usa_sinteticos"] is True

    diag = result["diagnostico"]
    kpis = diag["kpis"]
    for key in (
        "ventas_mensuales_prom",
        "ticket_meson_clp",
        "ticket_digital_clp",
        "tasa_sin_respuesta_pct",
        "conversion_rapida_pct",
    ):
        assert key in kpis

    pred = result["prediccion"]
    assert isinstance(pred["proyeccion"], pd.DataFrame)
    assert list(pred["proyeccion"].columns) == [
        "periodo",
        "ventas_base_clp",
        "ventas_con_mejora_clp",
    ]
    assert len(pred["oportunidades"]) >= 2

    sim = result["simulacion"]
    assert "costo_neto_mensual_clp" in sim
    for esc in ("pesimista", "moderado", "optimista"):
        assert esc in sim["escenarios"]
        assert "beneficio_neto_clp" in sim["escenarios"][esc]

    perfil = result["perfil"]
    assert perfil["cargo"]
    assert len(perfil["aviso_laboral_texto"]) > 50


def test_resilience_with_incomplete_uploaded_csv() -> None:
    """Garantiza que la app no se caiga si el usuario sube un CSV parcial."""
    partial_csv = io.StringIO("fecha,total\n2026-11-01,15000\n2026-11-02,22000\n")
    result = run_full_pipeline(file_or_path=partial_csv)

    assert len(result["df"]) == 2
    assert set(VENTAS_COLUMNS).issubset(result["df"].columns)
    assert result["datasets"]["usa_sinteticos"] is False
    assert result["perfil"]["cargo"]


def test_merged_src_modules_import_cleanly() -> None:
    """Valida los módulos en src/ a medida que los integrantes 1-4 hagan merge."""
    expected_modules = [
        ("data_manager", "load_data"),
        ("analytics", "get_diagnostics"),
        ("prediction", "predict_growth"),
        ("simulator", "simulate_scenarios"),
        ("recommender", "recommend_youth_profile"),
    ]
    for mod_name, fn_name in expected_modules:
        mod_file = SRC_DIR / f"{mod_name}.py"
        if mod_file.exists():
            mod = importlib.import_module(f"src.{mod_name}")
            assert hasattr(mod, fn_name), f"src/{mod_name}.py debe exponer {fn_name}()"
