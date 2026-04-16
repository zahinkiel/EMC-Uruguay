#!/usr/bin/env python3
from __future__ import annotations

import csv
import math
import re
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from statistics import mean, pstdev

ROOT = Path(__file__).resolve().parent
OUT_DIR = ROOT / "outputs"
MAPS_DIR = OUT_DIR / "maps"
TABLES_DIR = OUT_DIR / "tables"
REPORTS_DIR = OUT_DIR / "reports"

FNAME_RE = re.compile(r"LAT_(-?\d+(?:\.\d+)?)__LON_(-?\d+(?:\.\d+)?)")
REPRESENTATIVE_MONTHS = [1, 4, 7, 10]

INIA_STATIONS = {
    "La Estanzuela": (-34.3372222, -57.6922222),
    "Las Brujas": (-34.67, -56.34),
    "Salto Grande": (-31.2727778, -57.8908333),
    "Tacuarembó": (-31.7088889, -55.8266667),
    "Treinta y Tres": (-33.275, -54.1722222),
}

# Paradas viridis aproximadas (0..1 -> RGB)
VIRIDIS = [
    (68, 1, 84),
    (59, 82, 139),
    (33, 145, 140),
    (94, 201, 98),
    (253, 231, 37),
]


def parse_lat_lon(path: Path):
    m = FNAME_RE.search(path.name)
    if not m:
        return None, None
    return float(m.group(1)), float(m.group(2))


def emc_hailwood_horrobin(t_c: float, rh_pct: float) -> float:
    h = max(1e-6, min(0.999999, rh_pct / 100.0))
    w = 330.0 + 0.452 * t_c + 0.00415 * (t_c**2)
    k = 0.791 + 0.000463 * t_c - 0.000000844 * (t_c**2)
    k1 = 6.34 + 0.000775 * t_c - 0.0000935 * (t_c**2)
    k2 = 1.09 + 0.0284 * t_c - 0.0000904 * (t_c**2)

    term1 = (k * h) / (1.0 - k * h)
    term2 = (k1 * k * h + 2.0 * k1 * k2 * (k**2) * (h**2)) / (1.0 + k1 * k * h + k1 * k2 * (k**2) * (h**2))
    return (1800.0 / w) * (term1 + term2)


def month_from_year_doy(year: int, doy: int) -> int:
    date = datetime(year, 1, 1) + timedelta(days=doy - 1)
    return date.month


def read_power_rows(path: Path):
    lat, lon = parse_lat_lon(path)
    if lat is None:
        return []

    rows = []
    with path.open("r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            if line.strip().upper() == "-END HEADER-":
                break
        reader = csv.DictReader(f)
        for r in reader:
            year = int(r["YEAR"])
            doy = int(r["DOY"])
            t2m = float(r["T2M"])
            rh2m = float(r["RH2M"])
            month = month_from_year_doy(year, doy)
            emc = emc_hailwood_horrobin(t2m, rh2m)
            rows.append(
                {
                    "year": year,
                    "month": month,
                    "lat": lat,
                    "lon": lon,
                    "t2m": t2m,
                    "rh2m": rh2m,
                    "emc": emc,
                }
            )
    return rows


def aggregate_monthly(rows):
    bucket = defaultdict(list)
    for r in rows:
        key = (r["month"], r["lat"], r["lon"])
        bucket[key].append(r)

    out = []
    for (month, lat, lon), vals in sorted(bucket.items()):
        out.append(
            {
                "month": month,
                "lat": lat,
                "lon": lon,
                "emc": mean(v["emc"] for v in vals),
                "t2m": mean(v["t2m"] for v in vals),
                "rh2m": mean(v["rh2m"] for v in vals),
            }
        )
    return out


def color_for_value(v, vmin, vmax):
    if vmax <= vmin:
        return "rgb(128,128,128)"
    x = max(0.0, min(1.0, (v - vmin) / (vmax - vmin)))
    p = x * (len(VIRIDIS) - 1)
    i = int(math.floor(p))
    j = min(len(VIRIDIS) - 1, i + 1)
    t = p - i
    r = int(VIRIDIS[i][0] + t * (VIRIDIS[j][0] - VIRIDIS[i][0]))
    g = int(VIRIDIS[i][1] + t * (VIRIDIS[j][1] - VIRIDIS[i][1]))
    b = int(VIRIDIS[i][2] + t * (VIRIDIS[j][2] - VIRIDIS[i][2]))
    return f"rgb({r},{g},{b})"


def write_svg_map(month_rows, month, outfile: Path):
    width, height = 950, 760
    margin = 70

    lons = [r["lon"] for r in month_rows]
    lats = [r["lat"] for r in month_rows]
    emcs = [r["emc"] for r in month_rows]

    lon_min, lon_max = min(lons) - 0.2, max(lons) + 0.2
    lat_min, lat_max = min(lats) - 0.2, max(lats) + 0.2
    vmin, vmax = min(emcs), max(emcs)

    def xproj(lon):
        return margin + (lon - lon_min) / (lon_max - lon_min) * (width - 2 * margin)

    def yproj(lat):
        return height - margin - (lat - lat_min) / (lat_max - lat_min) * (height - 2 * margin)

    svg = []
    svg.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">')
    svg.append('<rect x="0" y="0" width="100%" height="100%" fill="white"/>')
    svg.append(f'<text x="{margin}" y="35" font-size="22" font-family="Arial">Uruguay EMC mensual (2024-{month:02d}) - NASA POWER + Hailwood-Horrobin</text>')

    # Ejes
    svg.append(f'<rect x="{margin}" y="{margin}" width="{width-2*margin}" height="{height-2*margin}" fill="none" stroke="black" stroke-width="1"/>')

    # Grilla ligera
    for i in range(6):
        xx = margin + i * (width - 2 * margin) / 5
        yy = margin + i * (height - 2 * margin) / 5
        svg.append(f'<line x1="{xx:.1f}" y1="{margin}" x2="{xx:.1f}" y2="{height-margin}" stroke="#e8e8e8"/>')
        svg.append(f'<line x1="{margin}" y1="{yy:.1f}" x2="{width-margin}" y2="{yy:.1f}" stroke="#e8e8e8"/>')

    # Puntos NASA
    for r in month_rows:
        x = xproj(r["lon"])
        y = yproj(r["lat"])
        c = color_for_value(r["emc"], vmin, vmax)
        svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="7" fill="{c}" stroke="black" stroke-width="0.4"/>')

    # Estaciones INIA (triángulos)
    for name, (lat, lon) in INIA_STATIONS.items():
        x = xproj(lon)
        y = yproj(lat)
        svg.append(
            f'<polygon points="{x:.1f},{y-8:.1f} {x-7:.1f},{y+6:.1f} {x+7:.1f},{y+6:.1f}" fill="white" stroke="black" stroke-width="1"/>'
        )
        svg.append(f'<text x="{x+9:.1f}" y="{y-9:.1f}" font-size="11" font-family="Arial">{name}</text>')

    # Barra de color
    cb_x, cb_y, cb_w, cb_h = width - 55, margin, 18, height - 2 * margin
    steps = 100
    for i in range(steps):
        frac = i / (steps - 1)
        val = vmin + frac * (vmax - vmin)
        c = color_for_value(val, vmin, vmax)
        y0 = cb_y + (1 - frac) * cb_h
        svg.append(f'<rect x="{cb_x}" y="{y0:.1f}" width="{cb_w}" height="{cb_h/steps+1:.2f}" fill="{c}" stroke="none"/>')
    svg.append(f'<rect x="{cb_x}" y="{cb_y}" width="{cb_w}" height="{cb_h}" fill="none" stroke="black"/>')
    svg.append(f'<text x="{cb_x-10}" y="{cb_y+12}" font-size="10" text-anchor="end">{vmax:.1f}%</text>')
    svg.append(f'<text x="{cb_x-10}" y="{cb_y+cb_h}" font-size="10" text-anchor="end">{vmin:.1f}%</text>')
    svg.append(f'<text x="{cb_x+cb_w/2}" y="{cb_y-8}" font-size="10" text-anchor="middle">EMC</text>')

    svg.append('</svg>')
    outfile.write_text("\n".join(svg), encoding="utf-8")


def nearest_proxy(month_rows, station_lat, station_lon):
    best = None
    for r in month_rows:
        dlat = r["lat"] - station_lat
        dlon = (r["lon"] - station_lon) * math.cos(math.radians(station_lat))
        dkm = 111.0 * math.sqrt(dlat * dlat + dlon * dlon)
        if best is None or dkm < best[0]:
            best = (dkm, r)
    return best


def write_csv(path: Path, rows, fieldnames):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in rows:
            w.writerow(r)


def quantile(sorted_vals, q):
    if not sorted_vals:
        return float("nan")
    pos = (len(sorted_vals) - 1) * q
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return sorted_vals[lo]
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (pos - lo)


def main():
    MAPS_DIR.mkdir(parents=True, exist_ok=True)
    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    all_rows = []
    for p in sorted(ROOT.glob("nasa_power__LAT_*__LON_*__20240101-20241231.csv")):
        all_rows.extend(read_power_rows(p))

    monthly = aggregate_monthly(all_rows)

    # Guardar tablas
    write_csv(TABLES_DIR / "emc_daily_all_points_2024.csv", all_rows, ["year", "month", "lat", "lon", "t2m", "rh2m", "emc"])
    write_csv(TABLES_DIR / "emc_monthly_grid_2024.csv", monthly, ["month", "lat", "lon", "emc", "t2m", "rh2m"])

    # Mapas
    by_month = defaultdict(list)
    for r in monthly:
        by_month[r["month"]].append(r)
    for m in REPRESENTATIVE_MONTHS:
        write_svg_map(by_month[m], m, MAPS_DIR / f"emc_2024_{m:02d}.svg")

    # Proxy estaciones
    proxy_rows = []
    for m in REPRESENTATIVE_MONTHS:
        month_rows = by_month[m]
        for station, (lat, lon) in INIA_STATIONS.items():
            dkm, near = nearest_proxy(month_rows, lat, lon)
            proxy_rows.append(
                {
                    "station": station,
                    "month": m,
                    "lat_station": lat,
                    "lon_station": lon,
                    "emc_satellite_proxy": round(near["emc"], 3),
                    "nearest_grid_lat": near["lat"],
                    "nearest_grid_lon": near["lon"],
                    "distance_km": round(dkm, 2),
                }
            )
    write_csv(
        TABLES_DIR / "emc_proxy_inia_stations_2024.csv",
        proxy_rows,
        [
            "station",
            "month",
            "lat_station",
            "lon_station",
            "emc_satellite_proxy",
            "nearest_grid_lat",
            "nearest_grid_lon",
            "distance_km",
        ],
    )

    # Reporte
    emcs = sorted(r["emc"] for r in all_rows)
    emc_mean = mean(emcs)
    emc_std = pstdev(emcs)
    monthly_country = []
    for m in range(1, 13):
        vals = [r["emc"] for r in monthly if r["month"] == m]
        monthly_country.append((m, mean(vals)))

    report = []
    report.append("# Reporte técnico EMC Uruguay (2024)")
    report.append("")
    report.append("## Objetivo")
    report.append("Generar mapas de contenido de humedad de equilibrio (EMC) de la madera para Uruguay en 4 momentos del año y comparar con puntos de estaciones INIA.")
    report.append("")
    report.append("## Datos y método")
    report.append("- Datos diarios locales: NASA POWER (T2M y RH2M) en una malla de puntos para 2024.")
    report.append("- Ecuación: Hailwood-Horrobin (Simpson, 1971), con salida EMC en %.")
    report.append("- Mapas: enero, abril, julio y octubre (promedios mensuales por punto).")
    report.append("- Comparación estaciones: se usaron coordenadas de estaciones INIA para extraer el píxel NASA más cercano (proxy).")
    report.append("- Limitación: por bloqueo de red del entorno CLI (HTTP 403), no se pudo descargar automáticamente una serie observada con humedad relativa de estaciones para validación directa EMC observado vs satélite.")
    report.append("")
    report.append("## Estadísticos EMC 2024")
    report.append(f"- Media: **{emc_mean:.2f}%**")
    report.append(f"- Desvío estándar: **{emc_std:.2f}**")
    report.append(f"- P10: **{quantile(emcs, 0.1):.2f}%**")
    report.append(f"- Mediana: **{quantile(emcs, 0.5):.2f}%**")
    report.append(f"- P90: **{quantile(emcs, 0.9):.2f}%**")
    report.append("")
    report.append("## EMC medio mensual (proxy país)")
    report.append("")
    report.append("| Mes | EMC medio (%) |")
    report.append("|---:|---:|")
    for m, v in monthly_country:
        report.append(f"| {m:02d} | {v:.2f} |")
    report.append("")
    report.append("## Archivos generados")
    report.append("- `outputs/maps/emc_2024_01.svg`")
    report.append("- `outputs/maps/emc_2024_04.svg`")
    report.append("- `outputs/maps/emc_2024_07.svg`")
    report.append("- `outputs/maps/emc_2024_10.svg`")
    report.append("- `outputs/tables/emc_daily_all_points_2024.csv`")
    report.append("- `outputs/tables/emc_monthly_grid_2024.csv`")
    report.append("- `outputs/tables/emc_proxy_inia_stations_2024.csv`")

    (REPORTS_DIR / "reporte_emc_uruguay_2024.md").write_text("\n".join(report), encoding="utf-8")

    print("OK: proceso completado")


if __name__ == "__main__":
    main()
