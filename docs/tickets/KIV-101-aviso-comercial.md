# KIV-101 · Aviso a Dirección Comercial

_Lo envía el responsable del repositorio, antes de poner KIV-101 en marcha. Las cifras de
"antes" son las del código del tag `phase-3` con los mismos siete días._

**Asunto: van a cambiar las cifras de ventas del cuadro de mando, también las de días
pasados**

Hemos corregido errores en el cálculo de las ventas. Del 1 al 7 de septiembre, el total
pasa de **20218.61 a 18490.74** (-1727.87 €) y de 171 a 156 ventas. No se ha perdido
ninguna venta: el cálculo anterior contaba algunas de más y sumaba libras y dólares como
si fueran euros.

**Por qué cambia el total**

| Motivo | Ventas | Importe |
| --- | ---: | ---: |
| Las compras de un cliente (C005) contaban doble desde que cambió su ficha | -11 | -1540.18 |
| Dos pedidos pagados en dos veces contaban doble | -2 | -344.50 |
| Un pedido cancelado seguía contando | -1 | -75.00 |
| Un pedido modificado contaba con sus dos versiones | -1 | -64.00 |
| Libras y dólares, ahora convertidos a euros | 0 | +295.81 |
| **Total** | **-15** | **-1727.87** |

**Por día**

| Día | Ventas antes | Ventas ahora | Importe antes | Importe ahora (€) |
| --- | ---: | ---: | ---: | ---: |
| 1 sep | 26 | 22 | 2872.34 | 2481.55 |
| 2 sep | 22 | 22 | 2784.01 | 2760.80 |
| 3 sep | 24 | 22 | 2932.86 | 2555.93 |
| 4 sep | 31 | 27 | 3828.78 | 3354.34 |
| 5 sep | 21 | 20 | 2356.36 | 2444.62 |
| 6 sep | 28 | 24 | 3044.92 | 2642.32 |
| 7 sep | 19 | 19 | 2399.34 | 2251.18 |

Además, seis ventas de madrugada pasan al día siguiente, porque ahora se usa la hora de
Madrid.

**Por país:** cambian España (13545.42 → 11731.74), Reino Unido (2634.92 → 2837.17) y
Estados Unidos (1455.27 → 1338.83). Los demás conservan su total.

**Mejores clientes:** son los mismos diez, en otro orden.

| Cliente | Puesto antes | Puesto ahora | Importe antes | Importe ahora (€) |
| --- | ---: | ---: | ---: | ---: |
| C005 | 1 | 1 | 1540.18 | 1540.18 |
| C027 | 2 | 2 | 1109.17 | 1109.17 |
| C003 | 3 | 3 | 1082.40 | 1082.40 |
| C025 | 7 | 4 | 836.57 | 978.80 |
| C014 | 4 | 5 | 980.12 | 905.12 |
| C004 | 6 | 6 | 947.72 | 871.88 |
| C021 | 9 | 7 | 699.14 | 818.00 |
| C006 | 5 | 8 | 952.17 | 817.67 |
| C002 | 8 | 9 | 743.10 | 743.10 |
| C011 | 10 | 10 | 673.83 | 673.83 |

**Qué tenéis que hacer**

- Si algún filtro usa el país vacío, cambiadlo: ahora es `UNKNOWN`.
- Si guardasteis cifras anteriores, no las comparéis con las nuevas.

**Qué no cambia:** las ventas siguen siendo brutas, sin restar devoluciones. Los días
pasados pueden seguir cambiando si la tienda corrige un pedido.
