"""Archivio real-time: salva ciò che la dashboard vedeva in ogni giorno di aggiornamento.

Perché serve: oggi le prove dei modelli usano dati rivisti, non quelli disponibili allora.
Salvando ogni giorno gli ultimi dati scaricati e le previsioni prodotte, tra qualche anno
avremo un archivio "come era noto in quel giorno", come il Real-Time Data Set della
Philadelphia Fed che Shapiro usa per il PIL americano.

Due archivi:
- archive/vintages/AAAA-MM-GG.json.gz: gli ultimi 36 mesi (o 12 trimestri) di ogni serie.
  Si scrive un nuovo file solo se qualche numero è cambiato rispetto al precedente.
- archive/forecasts.csv: una riga per barometro e giorno con previsione, consensus e riferimento.
"""
import csv
import gzip
import hashlib
import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "archive"
KEEP = {"M": 36, "Q": 12}


def _recent(points):
    freq = "Q" if points and "Q" in points[-1][0] else "M"
    return points[-KEEP[freq]:]


def save_vintage(history, today=None):
    """history = contenuto di history.json: {serie: {area: [[periodo, valore], ...]}}."""
    today = today or date.today().isoformat()
    folder = ROOT / "vintages"
    folder.mkdir(parents=True, exist_ok=True)
    snap = {sid: {area: _recent(pts) for area, pts in by_area.items()} for sid, by_area in history.items()}
    body = json.dumps(snap, sort_keys=True, separators=(",", ":")).encode()
    digest = hashlib.sha1(body).hexdigest()
    previous = sorted(folder.glob("*.json.gz"))
    if previous:
        with gzip.open(previous[-1], "rb") as f:
            if hashlib.sha1(f.read()).hexdigest() == digest:
                return None  # niente di nuovo da archiviare
    path = folder / f"{today}.json.gz"
    with gzip.open(path, "wb") as f:
        f.write(body)
    return path


def save_forecasts(barometers, today=None):
    """Aggiunge le previsioni del giorno (una volta sola per giorno e barometro)."""
    today = today or date.today().isoformat()
    ROOT.mkdir(parents=True, exist_ok=True)
    path = ROOT / "forecasts.csv"
    fields = ["run_date", "barometer", "forecast_date", "target_period", "value", "consensus", "benchmark"]
    seen = set()
    if path.exists():
        with path.open() as f:
            seen = {(r["run_date"], r["barometer"]) for r in csv.DictReader(f)}
    new = path.exists() is False
    with path.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        if new:
            w.writeheader()
        for b in barometers:
            if (today, b["id"]) in seen:
                continue
            last = b["latest"]
            w.writerow(dict(run_date=today, barometer=b["id"], forecast_date=last.get("date"),
                            target_period=last.get("target_period"), value=last.get("value"),
                            consensus=last.get("consensus"), benchmark=last.get("benchmark")))


def load_vintages(series_id, area="EA"):
    """Rilegge l'archivio: una tabella con una colonna per ogni giorno di pubblicazione.

    Esempio:
        v = load_vintages("hicp_total")
        v.bfill(axis=1).iloc[:, 0]   # la prima stima di ogni mese
    """
    import pandas as pd
    cols = {}
    for path in sorted((ROOT / "vintages").glob("*.json.gz")):
        with gzip.open(path, "rb") as f:
            snap = json.loads(f.read())
        pts = snap.get(series_id, {}).get(area)
        if pts:
            cols[path.name[:10]] = pd.Series({p: v for p, v in pts})
    return pd.DataFrame(cols)
