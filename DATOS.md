# Datos de ventas

**Origen:** "French Bakery Daily Sales" (Kaggle, usuario matthieugimbert), ventas por boleta de una panadería francesa, enero 2021 a septiembre 2022. Descargado desde una [copia en GitHub](https://github.com/anaya33/transaction-pattern-analysis). La licencia del original está por confirmar en Kaggle.

**No son ventas de una pyme chilena.** Es una panadería ficticia, construida sobre un patrón de ventas francés.

## Archivos

| Archivo | Contenido | Uso |
|---|---|---|
| `ventas.csv` | 181.702 filas, 105.855 boletas, 28-06-2025 a 13-12-2026 | Lo que la pyme sube a la app |
| `ventas_futuro.csv` | 50.976 filas, 29.829 boletas, 14-12-2026 a 26-03-2027 | Solo para medir el error del pronóstico. No mostrarlo como dato conocido |

## Columnas

| Columna | Tipo | Ejemplo |
|---|---|---|
| `venta_id` | entero | 150040 (una boleta puede tener varias filas) |
| `fecha` | AAAA-MM-DD | 2025-06-28 |
| `hora` | HH:MM | 08:38 |
| `producto` | texto | Baguette corriente |
| `categoria` | texto | Pan |
| `cantidad` | entero | 1 |
| `precio_unitario` | entero, CLP | 900 |
| `total` | entero, CLP | 900 |

## Qué se cambió

1. **Fechas:** corridas 234 semanas. Mantiene el día de la semana y hace calzar el verano francés con enero y febrero. Los feriados no calzan con los chilenos.
2. **Precios:** 1 € = $1.000, un supuesto y no el tipo de cambio real.
3. **Productos:** 40 traducidos. El resto quedó como "Otros productos" (11,6% de la venta).
4. **Limpieza:** se eliminaron 1.327 filas de 234.005 (devoluciones, precios en cero y una boleta anulada de 200 unidades).

## Qué no trae

Clientes, consultas, costos ni sueldos. Lo que se agregue de eso es sintético y debe quedar rotulado así.

Para regenerar: `python preparar_datos.py`
