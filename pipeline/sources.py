"""Scaricamento dati: Eurostat, BCE e FRED, con una cache su disco.

Ogni funzione restituisce serie pandas indicizzate per periodo (pd.Period),
così mensili e trimestrali si allineano senza ambiguità.
"""
import hashlib
import io
import json
import time
from pathlib import Path
from urllib.parse import urlencode

import pandas as pd
import requests

CACHE = Path(__file__).resolve().parent.parent / ".cache"
CACHE.mkdir(exist_ok=True)
HEADERS = {"User-Agent": "curl/8.5.0"}  # FRED rifiuta alcuni user agent "da browser"

EUROSTAT = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
ECB = "https://data-api.ecb.europa.eu/service/data/"

# Area euro: Eurostat usa codici diversi nel tempo. EA21 (dal 2026, con la Bulgaria) è
# quello corrente; EA20 ed EA (composizione variabile) servono come ripiego.
EA_CODES = ["EA21", "EA20", "EA"]
COUNTRIES = ["DE", "FR", "IT", "ES"]


def fetch(url, max_age_hours=12, retries=3):
    """Scarica un URL e lo salva in cache: le esecuzioni ripetute non pesano sui server."""
    path = CACHE / hashlib.sha1(url.encode()).hexdigest()
    if path.exists() and time.time() - path.stat().st_mtime < max_age_hours * 3600:
        return path.read_bytes()
    error = None
    for attempt in range(retries):
        try:
            r = requests.get(url, headers=HEADERS, timeout=180)
            r.raise_for_status()
            path.write_bytes(r.content)
            return r.content
        except Exception as e:  # noqa: BLE001
            error = e
            time.sleep(5 * (attempt + 1))
    if path.exists():  # meglio un dato di ieri che nessun dato
        return path.read_bytes()
    raise RuntimeError(f"Download fallito: {url}: {error}")


def to_period(label):
    """'2026-03' -> mese, '2026-Q1' -> trimestre, '2026' -> anno."""
    label = str(label)
    if "-Q" in label or "Q" in label[4:6]:
        return pd.Period(label.replace("-", ""), freq="Q")
    if len(label) == 7:
        return pd.Period(label, freq="M")
    if len(label) == 4:
        return pd.Period(label, freq="Y")
    return pd.Period(label[:10], freq="D")


def _jsonstat(d):
    """Converte la risposta JSON-stat di Eurostat in una tabella lunga."""
    ids, size = d["id"], d["size"]
    cats = {i: sorted(d["dimension"][i]["category"]["index"], key=d["dimension"][i]["category"]["index"].get) for i in ids}
    strides = [1] * len(ids)
    for k in range(len(ids) - 2, -1, -1):
        strides[k] = strides[k + 1] * size[k + 1]
    rows = []
    for flat, value in d.get("value", {}).items():
        flat, row = int(flat), {}
        for dim, stride in zip(ids, strides):
            row[dim] = cats[dim][flat // stride]
            flat %= stride
        row["value"] = value
        rows.append(row)
    return pd.DataFrame(rows)


def eurostat(dataset, filters, geos):
    """Una serie per area geografica. Per l'area euro sceglie il codice più aggiornato."""
    params = [("format", "JSON"), ("lang", "EN")]
    wanted = list(dict.fromkeys([g for g in geos if g != "EA"] + (EA_CODES if "EA" in geos else [])))
    params += [("geo", g) for g in wanted]
    for key, value in filters.items():
        for v in value if isinstance(value, list) else [value]:
            params.append((key, v))
    d = json.loads(fetch(EUROSTAT + dataset + "?" + urlencode(params)))
    df = _jsonstat(d)
    out = {}
    if df.empty:
        return out
    extra = [c for c in df.columns if c not in ("geo", "time", "value") and df[c].nunique() > 1]
    if extra:  # i filtri devono identificare una sola serie per paese
        raise ValueError(f"{dataset}: filtri ambigui su {extra}")
    for geo, g in df.groupby("geo"):
        s = pd.Series(g["value"].values, index=[to_period(t) for t in g["time"]]).sort_index()
        out[geo] = s
    if "EA" in geos:
        candidates = [out.pop(c) for c in EA_CODES if c in out]
        if candidates:  # il più aggiornato, poi il più lungo
            out["EA"] = max(candidates, key=lambda s: (s.index[-1], len(s)))
    return out


def ecb(flow, key):
    """Una serie della BCE (chiave SDMX completa)."""
    raw = fetch(f"{ECB}{flow}/{key}?format=csvdata")
    df = pd.read_csv(io.BytesIO(raw), dtype=str)
    s = pd.Series(pd.to_numeric(df["OBS_VALUE"], errors="coerce").values,
                  index=[to_period(t) for t in df["TIME_PERIOD"]])
    return s.dropna().sort_index()


def fred(series_id):
    raw = fetch(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}")
    df = pd.read_csv(io.BytesIO(raw))
    s = pd.to_numeric(df.iloc[:, 1], errors="coerce")
    s.index = pd.PeriodIndex(pd.to_datetime(df.iloc[:, 0]), freq="D")
    return s.dropna()


def monthly(s, how="mean"):
    """Porta una serie giornaliera a frequenza mensile (media del mese)."""
    if s.index.freqstr.startswith("M") or s.index.freqstr.startswith("Q"):
        return s
    m = s.groupby(s.index.asfreq("M"))
    return m.mean() if how == "mean" else m.last()
