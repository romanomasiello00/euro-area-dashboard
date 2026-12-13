"""Carica tutte le serie della configurazione e applica le trasformazioni."""
import sys

import pandas as pd

from config import ALL, SERIES
from sources import ecb, eurostat, fred, monthly

ECB_AREA = {"EA": "U2", "DE": "DE", "FR": "FR", "IT": "IT", "ES": "ES"}


def yoy(s):
    """Variazione % sullo stesso periodo dell'anno precedente (12 mesi o 4 trimestri)."""
    lag = 12 if s.index.freqstr.startswith("M") else 4
    # riallineiamo per periodo (non per posizione), così eventuali buchi non sfasano il calcolo
    prior = pd.Series(s.reindex([p - lag for p in s.index]).values, index=s.index)
    return (100 * (s / prior - 1)).dropna()


def diff(s):
    """Variazione in punti rispetto allo stesso periodo dell'anno precedente."""
    lag = 12 if s.index.freqstr.startswith("M") else 4
    prior = pd.Series(s.reindex([p - lag for p in s.index]).values, index=s.index)
    return (s - prior).dropna()


def raw(spec, cache):
    kind = spec["src"][0]
    geos = ALL if spec["geos"] == "all" else ["EA"]
    if kind == "eurostat":
        _, dataset, filters = spec["src"]
        return eurostat(dataset, filters, geos)
    if kind == "ecb":
        _, flow, key = spec["src"]
        return {"EA": monthly(ecb(flow, key))}
    if kind == "ecb_country":
        _, flow, key = spec["src"]
        out = {}
        for g in geos:
            try:
                out[g] = monthly(ecb(flow, key.format(c=ECB_AREA[g])))
            except Exception as e:  # noqa: BLE001
                print(f"  {spec['id']} {g}: non disponibile ({str(e)[:60]})", file=sys.stderr)
        return out
    if kind == "brent_eur":
        usd = monthly(fred("DCOILBRENTEU"))
        usd_per_eur = monthly(ecb("EXR", "D.USD.EUR.SP00.A"))
        return {"EA": (usd / usd_per_eur).dropna()}
    if kind == "spread":
        y = cache["yield_10y"]
        return {g: (y[g] - y["DE"]).dropna() for g in y if g not in ("DE",)}
    raise ValueError(kind)


def load():
    """Restituisce {id: {area: serie trasformata}} e un registro degli errori."""
    data, problems = {}, []
    for spec in SERIES:
        try:
            series = raw(spec, data)
        except Exception as e:  # noqa: BLE001
            problems.append(f"{spec['id']}: {e}")
            print("ERRORE", spec["id"], e, file=sys.stderr)
            continue
        if spec["transform"] == "yoy":
            series = {g: yoy(s) for g, s in series.items()}
        elif spec["transform"] == "diff":
            series = {g: diff(s) for g, s in series.items()}
        data[spec["id"]] = {g: s.dropna() for g, s in series.items() if len(s.dropna())}
        got = ", ".join(f"{g}:{s.index[-1]}" for g, s in data[spec["id"]].items())
        print(f"  {spec['id']:<20} {got}", file=sys.stderr)
    return data, problems


if __name__ == "__main__":
    load()
