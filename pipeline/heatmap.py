"""Heatmap: quanto ogni indicatore si discosta dalla sua "normalità".

Differenza rispetto all'originale di Adam Shapiro (USA):
- lì la normalità è la media 2016-2019, un periodo in cui l'economia americana era
  vicina alla piena occupazione e l'inflazione vicina al 2%;
- nell'area euro il 2016-2019 non è "normale": inflazione intorno all'1%, tassi negativi,
  disoccupazione ancora alta in Italia e Spagna. Usarlo farebbe sembrare "caldo"
  qualunque dato coerente con l'obiettivo BCE.
Quindi qui la base è 2002-2019 (due cicli completi, inclusa la crisi del debito) e, per i
tassi di inflazione, la media viene spostata in modo che l'inflazione totale di base
sia esattamente il 2%: il centro è un'inflazione coerente con l'obiettivo.
"""
import numpy as np
import pandas as pd

BASE_START, BASE_END = 2002, 2019
TARGET = 2.0


def baseline(s):
    """Media e deviazione standard nel periodo di riferimento (minimo 3 anni di dati)."""
    window = s[(s.index.year >= BASE_START) & (s.index.year <= BASE_END)]
    per_year = 12 if s.index.freqstr.startswith("M") else 4
    if len(window) < 3 * per_year:
        window = s[s.index.year < 2020]
        if len(window) < 3 * per_year:
            return None
    return float(window.mean()), float(window.std(ddof=1))


def to_months(s, months):
    """Allinea una serie mensile o trimestrale su una griglia di mesi."""
    if s.index.freqstr.startswith("M"):
        return s.reindex(months)
    return pd.Series([s.get(m.asfreq("Q"), np.nan) for m in months], index=months)


def build(data, series_cfg, areas, n_months=24):
    last = max(s.index[-1].asfreq("M") if not s.index.freqstr.startswith("M") else s.index[-1]
               for d in data.values() for s in d.values() if s.index.freqstr[0] in "MQ")
    months = pd.period_range(last - n_months + 1, last, freq="M")
    # quanto spostare i tassi di inflazione per area: 2% meno la media dell'inflazione totale di base
    shift = {}
    for area, s in data.get("hicp_total", {}).items():
        b = baseline(s)
        shift[area] = TARGET - b[0] if b else 0.0
    rows = []
    for spec in series_cfg:
        if spec["id"] not in data:
            continue
        cells = {}
        for area in areas:
            s = data[spec["id"]].get(area)
            if s is None:
                continue
            b = baseline(s)
            center = sd = None
            if b and b[1] > 0:
                center, sd = b
                if spec.get("inflation"):
                    center += shift.get(area, 0.0)
            grid = to_months(s, months)
            sign = -1 if spec.get("invert") else 1
            z = ((grid - center) / sd * sign) if center is not None else grid * np.nan
            cells[area] = dict(
                values=[None if np.isnan(v) else round(float(v), 2) for v in grid],
                z=[None if np.isnan(v) else round(float(v), 2) for v in z],
                latest=round(float(s.iloc[-1]), 2), latest_period=str(s.index[-1]),
                center=None if center is None else round(center, 2), sd=None if sd is None else round(sd, 2))
        if cells:
            rows.append(dict(id=spec["id"], tab=spec["tab"], group=spec["group"], label=spec["label"],
                             freq=spec["freq"], invert=bool(spec.get("invert")), inflation=bool(spec.get("inflation")),
                             cells=cells))
    return dict(months=[str(m) for m in months], base_years=[BASE_START, BASE_END], target=TARGET,
                inflation_shift={k: round(v, 2) for k, v in shift.items()}, rows=rows)


def histories(data, start=2000):
    """Storia completa (dal 2000) per i grafici della dashboard."""
    out = {}
    for sid, by_area in data.items():
        out[sid] = {}
        for area, s in by_area.items():
            s = s[s.index.year >= start]
            out[sid][area] = [[str(p), round(float(v), 3)] for p, v in s.items()]
    return out
