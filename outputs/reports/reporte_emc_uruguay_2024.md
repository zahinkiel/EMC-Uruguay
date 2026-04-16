# Reporte técnico EMC Uruguay (2024)

## Objetivo
Generar mapas de contenido de humedad de equilibrio (EMC) de la madera para Uruguay en 4 momentos del año y comparar con puntos de estaciones INIA.

## Datos y método
- Datos diarios locales: NASA POWER (T2M y RH2M) en una malla de puntos para 2024.
- Ecuación: Hailwood-Horrobin (Simpson, 1971), con salida EMC en %.
- Mapas: enero, abril, julio y octubre (promedios mensuales por punto).
- Comparación estaciones: se usaron coordenadas de estaciones INIA para extraer el píxel NASA más cercano (proxy).
- Limitación: por bloqueo de red del entorno CLI (HTTP 403), no se pudo descargar automáticamente una serie observada con humedad relativa de estaciones para validación directa EMC observado vs satélite.

## Estadísticos EMC 2024
- Media: **15.89%**
- Desvío estándar: **3.88**
- P10: **10.86%**
- Mediana: **15.59%**
- P90: **21.39%**

## EMC medio mensual (proxy país)

| Mes | EMC medio (%) |
|---:|---:|
| 01 | 12.23 |
| 02 | 12.75 |
| 03 | 15.19 |
| 04 | 17.22 |
| 05 | 18.52 |
| 06 | 19.56 |
| 07 | 17.85 |
| 08 | 17.92 |
| 09 | 17.09 |
| 10 | 15.23 |
| 11 | 14.08 |
| 12 | 13.00 |

## Archivos generados
- `outputs/maps/emc_2024_01.svg`
- `outputs/maps/emc_2024_04.svg`
- `outputs/maps/emc_2024_07.svg`
- `outputs/maps/emc_2024_10.svg`
- `outputs/tables/emc_daily_all_points_2024.csv`
- `outputs/tables/emc_monthly_grid_2024.csv`
- `outputs/tables/emc_proxy_inia_stations_2024.csv`