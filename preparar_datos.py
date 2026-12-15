"""Adapta las ventas de una panadería francesa (dataset público) al contexto de la demo.

Uso:  python preparar_datos.py [archivo_original.csv]
Sin argumento descarga el original. Genera ventas.csv y ventas_futuro.csv.
"""
from pathlib import Path
import sys
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent / "data"

URL = ("https://raw.githubusercontent.com/anaya33/"
       "transaction-pattern-analysis/main/Bakery%20sales.csv")
CLP_POR_EURO = 1000        # SUPUESTO de la demo, no es el tipo de cambio real
SEMANAS = 234              # 4,5 años: conserva el día de la semana y pasa el verano a ene-feb
HOY = "2026-12-13"         # último día que "conoce" la pyme

# producto original -> (nombre en español, categoría)
PRODUCTOS = {
    "TRADITIONAL BAGUETTE": ("Baguette tradicional", "Pan"),
    "BAGUETTE": ("Baguette corriente", "Pan"),
    "BANETTE": ("Baguette rústica", "Pan"),
    "PAIN BANETTE": ("Pan rústico", "Pan"),
    "CEREAL BAGUETTE": ("Baguette de cereales", "Pan"),
    "SPECIAL BREAD": ("Pan especial", "Pan"),
    "VIK BREAD": ("Pan de semillas", "Pan"),
    "CAMPAGNE": ("Pan de campo", "Pan"),
    "BOULE 400G": ("Pan redondo 400 g", "Pan"),
    "BOULE 200G": ("Pan redondo 200 g", "Pan"),
    "MOISSON": ("Pan multigrano", "Pan"),
    "COMPLET": ("Pan integral", "Pan"),
    "PAIN": ("Pan corriente", "Pan"),
    "SEIGLE": ("Pan de centeno", "Pan"),
    "CROISSANT": ("Croissant", "Bollería"),
    "PAIN AU CHOCOLAT": ("Pan de chocolate", "Bollería"),
    "BRIOCHE": ("Brioche", "Bollería"),
    "DIVERS VIENNOISERIE": ("Bollería surtida", "Bollería"),
    "PAIN AUX RAISINS": ("Caracol de pasas", "Bollería"),
    "CROISSANT AMANDES": ("Croissant de almendras", "Bollería"),
    "PAIN CHOCO AMANDES": ("Pan de chocolate y almendras", "Bollería"),
    "CHAUSSON AUX POMMES": ("Empanadita de manzana", "Bollería"),
    "KOUIGN AMANN": ("Pastel de mantequilla individual", "Pastelería"),
    "GD KOUIGN AMANN": ("Pastel de mantequilla grande", "Pastelería"),
    "GRAND FAR BRETON": ("Flan bretón grande", "Pastelería"),
    "TARTELETTE": ("Tartaleta", "Pastelería"),
    "TARTELETTE FRAISE": ("Tartaleta de frutilla", "Pastelería"),
    "ECLAIR": ("Éclair", "Pastelería"),
    "FINANCIER X5": ("Financier x5", "Pastelería"),
    "COOKIE": ("Galletón", "Pastelería"),
    "TARTE FRUITS 6P": ("Tarta de frutas 6 personas", "Pastelería"),
    "TARTE FRUITS 4P": ("Tarta de frutas 4 personas", "Pastelería"),
    "DIVERS PATISSERIE": ("Pastelería surtida", "Pastelería"),
    "PARIS BREST": ("Paris-Brest", "Pastelería"),
    "FORMULE SANDWICH": ("Combo sándwich", "Comida preparada"),
    "SANDWICH COMPLET": ("Sándwich completo", "Comida preparada"),
    "SAND JB EMMENTAL": ("Sándwich jamón queso", "Comida preparada"),
    "TRAITEUR": ("Plato preparado", "Comida preparada"),
    "BOISSON 33CL": ("Bebida 330 cc", "Bebidas"),
    "COUPE": ("Servicio de rebanado", "Servicio"),
}


def preparar(origen=URL):
    d = pd.read_csv(origen, index_col=0)
    d["precio"] = (d["unit_price"].str.replace(" €", "", regex=False)
                   .str.replace(",", ".", regex=False).astype(float))
    n0 = len(d)
    # fuera: devoluciones, precio cero, y la boleta de 200 unidades que se anuló
    d = d[(d["Quantity"] > 0) & (d["precio"] > 0) & (d["Quantity"] < 200)]
    print(f"Filas originales {n0:,} | eliminadas {n0 - len(d):,}")

    fecha = pd.to_datetime(d["date"]) + pd.Timedelta(weeks=SEMANAS)
    v = pd.DataFrame({
        "venta_id": d["ticket_number"].astype(int),
        "fecha": fecha.dt.strftime("%Y-%m-%d"),
        "hora": d["time"],
        "producto": d["article"].map(lambda a: PRODUCTOS.get(a, ("Otros productos", ""))[0]),
        "categoria": d["article"].map(lambda a: PRODUCTOS.get(a, ("", "Otros"))[1]),
        "cantidad": d["Quantity"].astype(int),
        "precio_unitario": ((d["precio"] * CLP_POR_EURO / 10).round() * 10).astype(int),
    })
    v["total"] = v["cantidad"] * v["precio_unitario"]
    v = v.sort_values(["fecha", "hora", "venta_id"], kind="stable")
    return v[v["fecha"] <= HOY], v[v["fecha"] > HOY]


if __name__ == "__main__":
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    pasado, futuro = preparar(sys.argv[1] if len(sys.argv) > 1 else URL)
    pasado.to_csv(DATA_DIR / "ventas.csv", index=False)
    futuro.to_csv(DATA_DIR / "ventas_futuro.csv", index=False)
    for nombre, x in (("data/ventas.csv", pasado), ("data/ventas_futuro.csv", futuro)):
        print(f"{nombre}: {len(x):,} filas, {x['venta_id'].nunique():,} boletas, "
              f"{x['fecha'].min()} a {x['fecha'].max()}")
