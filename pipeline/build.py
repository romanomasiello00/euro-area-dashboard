"""Esegue tutta la pipeline e scrive i JSON letti dalla dashboard (site/data)."""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

import archive
import barometers
import heatmap
from config import ALL, AREA_NAMES, SERIES, TABS
from data import load

OUT = Path(__file__).resolve().parent.parent / "site" / "data"


def clean(o):
    """JSON non accetta NaN né tipi numpy."""
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return None if np.isnan(o) else round(float(o), 4)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, pd.Period):
        return str(o)
    return o


def write(name, obj):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(clean(obj), ensure_ascii=False, separators=(",", ":")))
    print(f"scritto {name}: {(OUT / name).stat().st_size / 1024:.0f} KB", file=sys.stderr)


def main(skip_models=False):
    data, problems = load()
    heat = heatmap.build(data, SERIES, ALL)
    write("heatmap.json", heat)
    hist = heatmap.histories(data)
    write("history.json", hist)
    saved = archive.save_vintage(clean(hist))
    print(f"archivio vintage: {saved.name if saved else 'nessuna novità'}", file=sys.stderr)
    last_month = pd.Period(heat["months"][-1], freq="M")
    if not skip_models:
        months = pd.period_range("1997-01", last_month, freq="M")
        baro = clean(barometers.build(data, months))
        write("barometers.json", baro)
        archive.save_forecasts(baro)
    meta = dict(generated=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), areas=AREA_NAMES, tabs=TABS,
                problems=problems,
                series=[dict(id=s["id"], label=s["label"], tab=s["tab"], group=s["group"], source=" / ".join(map(str, s["src"][:2])),
                             freq=s["freq"]) for s in SERIES])
    write("meta.json", meta)


if __name__ == "__main__":
    main(skip_models="--skip-models" in sys.argv)
