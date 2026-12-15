"""Genera consultas.csv, pedidos.csv y clientes.csv (SINTÉTICOS) a partir de ventas.csv.

Uso:  python generar_sinteticos.py
Todos los supuestos están en las constantes de abajo. Con la misma semilla
siempre salen los mismos archivos.
"""
from pathlib import Path
import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent / "data"
rng = np.random.default_rng(2026)

CONSULTAS_POR_BOLETA = 0.06          # unas 12 consultas en un día normal
CANALES = {"WhatsApp": 0.60, "Instagram": 0.25, "Teléfono": 0.15}
# motivo: (frecuencia, probabilidad de venta si se responde al tiro)
MOTIVOS = {
    "Encargo": (0.30, 0.70),
    "Disponibilidad": (0.25, 0.45),
    "Precio": (0.25, 0.35),
    "Horario": (0.16, 0.10),
    "Reclamo": (0.04, 0.00),
}
HORAS = {8: 4, 9: 7, 10: 11, 11: 13, 12: 11, 13: 6, 14: 4, 15: 4, 16: 6,
         17: 8, 18: 9, 19: 8, 20: 5, 21: 3, 22: 1}
# boletas por hora: bajo HOLGADO se responde casi todo, sobre SATURADO casi nada
HOLGADO, SATURADO = 15, 70
RESPUESTA_MAX, RESPUESTA_MIN, RESPUESTA_CERRADO = 0.95, 0.35, 0.80
CLIENTE_NUEVO = 0.40
ESTADOS = {"Entregado": 0.92, "Cancelado": 0.05, "No retirado": 0.03}
COMUNAS = ["El Quisco", "Algarrobo", "El Tabo", "Cartagena", "San Antonio", "Santiago"]
PESO_NORMAL = [0.50, 0.18, 0.14, 0.06, 0.07, 0.05]
PESO_VERANO = [0.30, 0.14, 0.11, 0.05, 0.05, 0.35]   # llegan veraneantes


def elegir(opciones, pesos):
    p = np.array(list(pesos), float)
    return list(opciones)[rng.choice(len(p), p=p / p.sum())]


def efecto_demora(minutos):
    """Mientras más se demora la respuesta, menos se vende."""
    return 1.0 if minutos <= 15 else 0.85 if minutos <= 60 else 0.60 if minutos <= 240 else 0.35


ventas = pd.read_csv(DATA_DIR / "ventas.csv")
ventas["h"] = ventas["hora"].str[:2].astype(int)
carga = ventas.groupby(["fecha", "h"])["venta_id"].nunique().to_dict()
boletas_dia = ventas.groupby("fecha")["venta_id"].nunique()
apertura = ventas.groupby("fecha")["hora"].min()
abiertos = sorted(apertura.index)
ultimo = pd.Timestamp(abiertos[-1])

# ---------- consultas ----------
filas = []
for dia in pd.date_range(abiertos[0], abiertos[-1]):
    f = dia.strftime("%Y-%m-%d")
    base = boletas_dia.get(f, boletas_dia.median() * 0.5)      # cerrado: igual escriben
    for _ in range(rng.poisson(base * CONSULTAS_POR_BOLETA)):
        h, m = elegir(HORAS, HORAS.values()), int(rng.integers(60))
        motivo = elegir(MOTIVOS, [x[0] for x in MOTIVOS.values()])
        n = carga.get((f, h), 0)
        llega = dia + pd.Timedelta(hours=h, minutes=m)
        if n > 0:                                              # local atendiendo
            presion = np.clip((n - HOLGADO) / (SATURADO - HOLGADO), 0, 1)
            p = RESPUESTA_MAX - (RESPUESTA_MAX - RESPUESTA_MIN) * presion
            minutos = max(1, rng.lognormal(np.log(6 + 1.2 * n), 0.6))
        else:                                                  # cerrado: responde al abrir
            p = RESPUESTA_CERRADO
            abre = next((pd.Timestamp(f"{d} {apertura[d]}") for d in abiertos
                         if d >= f and pd.Timestamp(f"{d} {apertura[d]}") > llega), None)
            tarde = pd.Timestamp(f"{f} 16:00")
            if carga.get((f, 16), 0) and llega < tarde and h >= 13:
                abre = tarde
            if abre is None:                                   # después del último día
                p, abre = 0, llega
            minutos = (abre - llega).total_seconds() / 60 + rng.integers(5, 60)
        ok = rng.random() < p
        vende = ok and rng.random() < MOTIVOS[motivo][1] * efecto_demora(minutos)
        filas.append((f, f"{h:02d}:{m:02d}", elegir(CANALES, CANALES.values()), motivo,
                      bool(ok), round(minutos) if ok else pd.NA, bool(vende)))

consultas = pd.DataFrame(filas, columns=["fecha", "hora", "canal", "motivo", "respondida",
                                         "minutos_respuesta", "termino_en_venta"])
consultas = consultas.sort_values(["fecha", "hora"], kind="stable").reset_index(drop=True)
consultas.insert(0, "consulta_id", np.arange(1, len(consultas) + 1))
consultas["minutos_respuesta"] = consultas["minutos_respuesta"].astype("Int64")

# ---------- pedidos y clientes ----------
# un pedido entregado ES una boleta que ya existe en ventas.csv (no suma plata nueva)
totales = ventas.groupby(["fecha", "venta_id"], as_index=False)["total"].sum()
totales = totales[totales["total"].between(5000, 60000)]
disponibles = {f: g.set_index("venta_id")["total"] for f, g in totales.groupby("fecha")}

clientes, pedidos = [], []
for c in consultas[consultas["termino_en_venta"]].itertuples():
    respondida = pd.Timestamp(f"{c.fecha} {c.hora}") + pd.Timedelta(minutes=int(c.minutos_respuesta))
    entrega = respondida.normalize() + pd.Timedelta(days=int(rng.integers(1, 5)))
    while entrega <= ultimo and entrega.strftime("%Y-%m-%d") not in apertura.index:
        entrega += pd.Timedelta(days=1)
    f = entrega.strftime("%Y-%m-%d")

    conocidos = [x for x in clientes if x["canal"] == c.canal]
    if not conocidos or rng.random() < CLIENTE_NUEVO:
        verano = pd.Timestamp(c.fecha).month in (1, 2)
        cli = {"cliente_id": len(clientes) + 1, "canal": c.canal,
               "comuna": elegir(COMUNAS, PESO_VERANO if verano else PESO_NORMAL)}
        clientes.append(cli)
    else:
        cli = conocidos[rng.integers(len(conocidos))]

    estado = "Pendiente" if entrega > ultimo else elegir(ESTADOS, ESTADOS.values())
    venta_id = pd.NA
    if estado == "Entregado":
        s = disponibles[f]
        venta_id = s.index[rng.choice(len(s))]
        monto = s[venta_id]
        disponibles[f] = s.drop(venta_id)
    else:
        monto = totales["total"].iloc[rng.integers(len(totales))]
    pedidos.append((cli["cliente_id"], f, int(monto), estado, c.consulta_id, venta_id))

pedidos = pd.DataFrame(pedidos, columns=["cliente_id", "fecha", "monto", "estado",
                                         "consulta_id", "venta_id"])
pedidos = pedidos.sort_values(["fecha", "consulta_id"]).reset_index(drop=True)
pedidos.insert(0, "pedido_id", np.arange(1, len(pedidos) + 1))
pedidos["venta_id"] = pedidos["venta_id"].astype("Int64")

clientes = pd.DataFrame(clientes)
primera = pedidos[pedidos["estado"] == "Entregado"].groupby("cliente_id")["fecha"].min()
clientes["primera_compra"] = clientes["cliente_id"].map(primera)

DATA_DIR.mkdir(parents=True, exist_ok=True)
for nombre, t in (("clientes", clientes), ("consultas", consultas), ("pedidos", pedidos)):
    t.to_csv(DATA_DIR / f"{nombre}.csv", index=False)
    print(f"data/{nombre}.csv: {len(t):,} filas")
