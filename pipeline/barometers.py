"""Barometri dell'area euro: previsioni con regressioni Ridge.

Cinque barometri, in due famiglie (vedi docs/SPIEGAZIONE.md per il perché):

1. "Consensus + correzione" (stesso schema dei modelli GDP di Adam Shapiro): si parte dalla
   media della Survey of Professional Forecasters della BCE e una Ridge stima di quanto
   il consensus sbaglierà, usando i dati disponibili al momento dell'indagine.
   - inflazione a 12 mesi, PIL a un anno, disoccupazione a 12 mesi.
2. Modelli diretti, dove la SPF non ha l'orizzonte giusto:
   - inflazione a 3 mesi (lo stesso orizzonte del barometro attuale di Shapiro);
   - nowcast del PIL del trimestre in corso (bridge regression, come il suo nowcast mensile).

Ogni previsione storica usa solo dati che sarebbero stati pubblicati a quella data
(ritardi di pubblicazione approssimati), ma su dati rivisti: non è un vero real-time.
"""
import warnings

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge

from sources import ecb, eurostat

warnings.filterwarnings("ignore")

# Mesi tra la fine del periodo di riferimento e la fine del mese in cui il dato è pubblicato.
LAG = {
    "hicp_total": 0, "hicp_tot_x_nrg_food": 0, "hicp_serv": 0, "hicp_igd_nnrg": 0, "hicp_nrg": 0, "hicp_food": 0,
    "exp_consumers": 0, "exp_industry": 0, "exp_services": 0, "exp_retail": 0, "esi": 0, "conf_industry": 0,
    "conf_services": 0, "conf_consumers": 0, "conf_retail": 0, "conf_construction": 0, "prod_expect": 0,
    "order_books": 0, "eei": 0, "unemp_expect": 0, "capacity": -2,
    "brent_eur": 0, "deposit_rate": 0, "yield_2y": 0, "yield_10y": 0, "spread_bund": 0, "ciss": 0, "neer": 0,
    "unemployment": 1, "unemployment_youth": 1, "loans_firms": 1, "loans_households": 1, "m3": 1,
    "gdp": 1, "employment": 2,
    "ip_total": 2, "ip_manuf": 2, "ip_capital": 2, "construction": 2, "retail": 2, "ppi_total": 2, "ppi_consumer": 2,
    "ppi_intermediate": 2, "ppi_energy": 2, "import_prices": 2, "rate_firms": 2, "rate_mortgage": 2,
    "consumption": 3, "investment": 3, "exports": 3, "gdp_deflator": 3, "lci_wages": 3, "lci_total": 3, "ulc": 3,
    "productivity": 3, "vacancy_rate": 3, "employment_rate": 4, "activity_rate": 4, "house_prices": 4,
}
DEFAULT_LAG = 1
ALPHAS = [1, 3, 10, 30, 100, 300, 1000, 3000]
SETTINGS = (1.0, 0.25)  # (penalità per osservazione, peso della correzione): gli stessi di Shapiro


# ---------------------------------------------------------------- pannello informativo
def info_panel(data, months):
    """Per ogni mese t: il valore più recente di ogni serie che era già pubblicato a fine t."""
    cols = {}
    for sid, by_area in data.items():
        s = by_area.get("EA")
        if s is None or len(s) < 24:
            continue
        lag = LAG.get(sid, DEFAULT_LAG)
        if s.index.freqstr.startswith("M"):
            avail = pd.Series(s.values, index=s.index + lag)
        else:
            avail = pd.Series(s.values, index=[q.asfreq("M", "end") + lag for q in s.index])
        avail = avail[~avail.index.duplicated(keep="last")]
        cols[sid] = avail.reindex(pd.period_range(min(avail.index[0], months[0]), months[-1], freq="M")).ffill(limit=3).reindex(months)
    return pd.DataFrame(cols, index=months)


def with_lags(panel, lags):
    parts = [panel.add_suffix("_l0")]
    for k in lags:
        parts.append((panel - panel.shift(k)).add_suffix(f"_d{k}"))
    return pd.concat(parts, axis=1)


# ---------------------------------------------------------------- Ridge con validazione cronologica
def _prep(xtr, xte, min_obs=36):
    """Imputa con la mediana di stima, standardizza; tiene solo le colonne con abbastanza dati."""
    keep = xtr.notna().sum() >= min(min_obs, int(0.6 * len(xtr)))
    xtr, xte = xtr.loc[:, keep], xte.loc[:, keep]
    med = xtr.median()
    xtr, xte = xtr.fillna(med), xte.fillna(med)
    mu, sd = xtr.mean(), xtr.std().replace(0, 1)
    return ((xtr - mu) / sd).to_numpy(), ((xte - mu) / sd).to_numpy()


def choose_alpha(x, y, folds=3, size=18, gap=3):
    """Come Shapiro: tre finestre di validazione cronologiche, con uno stacco tra stima e verifica."""
    n = len(y)
    best, best_err = ALPHAS[3], np.inf
    for a in ALPHAS:
        errs = []
        for f in range(folds):
            end = n - (folds - 1 - f) * size
            start = end - size
            if start - gap < 36:
                continue
            xtr, ytr = x.iloc[: start - gap], y.iloc[: start - gap]
            xva, yva = x.iloc[start:end], y.iloc[start:end]
            a_tr, a_va = _prep(xtr, xva)
            m = Ridge(alpha=a).fit(a_tr, ytr)
            errs.append(np.mean((m.predict(a_va) - yva.to_numpy()) ** 2))
        if errs and np.mean(errs) < best_err:
            best, best_err = a, np.mean(errs)
    return best


def ridge_predict(xtr, ytr, xte, alpha):
    a_tr, a_te = _prep(xtr, xte)
    return Ridge(alpha=alpha).fit(a_tr, ytr.to_numpy()).predict(a_te)


def rmse(e):
    e = np.asarray(e, dtype=float)
    return float(np.sqrt(np.nanmean(e ** 2)))


def dial(history, value_key="value", bench_key="benchmark"):
    """Posizione da -1 a +1: metà sinistra e destra scalate su gap minimo e massimo storici."""
    gaps = [h[value_key] - h[bench_key] for h in history if h.get(value_key) is not None and h.get(bench_key) is not None]
    # 5° e 95° percentile invece di minimo e massimo: il 2020 schiaccerebbe tutto il resto vicino al centro
    lo, hi = float(np.percentile(gaps, 5)), float(np.percentile(gaps, 95))
    for h in history:
        g = h[value_key] - h[bench_key]
        h["position"] = round(max(-1, g / -lo * 1) if g < 0 else min(1, g / hi), 3) if lo < 0 < hi else 0
    return dict(min_gap=round(lo, 3), max_gap=round(hi, 3))


# ---------------------------------------------------------------- 1) inflazione a 3 mesi (diretto)
def inflation_3m(panel, gbm_check=True):
    """Prevede l'inflazione totale a/a fra 3 mesi: valore attuale + variazione stimata dalla Ridge."""
    h = 3
    x = with_lags(panel, [3, 12])
    y_now = panel["hicp_total"]
    target = y_now.shift(-h)  # inflazione pubblicata a t+3
    delta = target - y_now
    rows, alpha = [], None
    origins = [t for t in panel.index if t.year >= 2005 and not np.isnan(y_now.get(t, np.nan))]
    for t in origins:
        # etichette già note a fine t: origini s con s + 3 <= t
        train_idx = [s for s in panel.index if s + h <= t and s.year >= 1999 and not np.isnan(delta.get(s, np.nan))]
        if len(train_idx) < 60:
            continue
        xtr, ytr = x.loc[train_idx], delta.loc[train_idx]
        if alpha is None or t.month == 1:  # ritaratura annuale, a gennaio
            alpha = choose_alpha(xtr, ytr)
        pred = float(ridge_predict(xtr, ytr, x.loc[[t]], alpha)[0])
        row = dict(date=str(t), target_period=str(t + h), value=round(float(y_now[t] + pred), 3),
                   naive=round(float(y_now[t]), 3), benchmark=2.0, alpha=alpha,
                   actual=None if np.isnan(target.get(t, np.nan)) else round(float(target[t]), 3))
        if gbm_check and row["actual"] is not None:
            a_tr, a_te = _prep(xtr, x.loc[[t]])
            g = HistGradientBoostingRegressor(max_iter=200, learning_rate=0.05, max_depth=3, random_state=0).fit(a_tr, ytr)
            row["gbm"] = round(float(y_now[t] + g.predict(a_te)[0]), 3)
        rows.append(row)
    scale = dial(rows)
    test = [r for r in rows if r["actual"] is not None and r["date"] >= "2012-01"]
    stats = dict(period=f"{test[0]['date']} – {test[-1]['date']}", n=len(test),
                 rmse_model=rmse([r["value"] - r["actual"] for r in test]),
                 rmse_naive=rmse([r["naive"] - r["actual"] for r in test]),
                 rmse_gbm=rmse([r.get("gbm", np.nan) - r["actual"] for r in test]))
    return dict(id="inflation_3m", title="Inflazione fra 3 mesi", unit="% a/a", target="HICP totale, variazione a/a, 3 mesi dopo l'ultimo dato",
                family="direct", benchmark_label="Obiettivo BCE 2%", history=rows, scale=scale, backtest=stats,
                method="Ridge sulla variazione attesa dell'inflazione totale, con tutti gli indicatori dell'area euro "
                       "(livelli e variazioni a 3 e 12 mesi), ritardi di pubblicazione, finestra crescente dal 1999, "
                       "penalità scelta ogni gennaio con 3 finestre di validazione cronologiche.")


# ---------------------------------------------------------------- 2) consensus SPF + Ridge sulla sorpresa
def spf_table(target_key, flow_freq, lt_key, horizon_months):
    """Una riga per indagine SPF: mese dell'indagine, periodo obiettivo, consensus e attese di lungo periodo."""
    cons = ecb("SPF", target_key)
    lt = ecb("SPF", lt_key)
    rows = []
    for target, value in cons.items():
        target_m = target if flow_freq == "M" else target.asfreq("M", "end")
        origin = target_m - horizon_months + 1
        lt_val = lt.get(origin.asfreq("Q"), np.nan)
        rows.append(dict(target=target, origin=origin, consensus=float(value), lt_value=float(lt_val)))
    return pd.DataFrame(rows).sort_values("origin").reset_index(drop=True)


def consensus_model(name, table, actual, actual_lag, panel, features, title, unit, target_text, bench_label,
                    bench_from_lt=True, bench_fixed=None, bench_col=None):
    """Consensus + Ridge sulla sorpresa del consensus, con impostazioni fisse (vedi SETTINGS)."""
    x_all = panel[features].copy()
    tab = table.copy()
    tab["actual"] = [actual.get(t, np.nan) for t in tab.target]
    # mese in cui il risultato diventa noto
    tab["known"] = [(t if t.freqstr.startswith("M") else t.asfreq("M", "end")) + actual_lag for t in tab.target]
    tab["surprise"] = tab.actual - tab.consensus
    # informazioni disponibili a fine mese precedente l'indagine (le risposte arrivano a inizio mese)
    xrows = pd.DataFrame([x_all.loc[o - 1] if (o - 1) in x_all.index else pd.Series(index=features, dtype=float)
                          for o in tab.origin])
    xrows.index = tab.index
    xrows["consensus"] = tab.consensus

    def run(penalty, weight, rows_idx):
        preds = {}
        for i in rows_idx:
            o = tab.origin[i]
            tr = tab[(tab.known <= o) & tab.surprise.notna() & (tab.target.map(lambda t: t.year) != 2020)]
            if len(tr) < 24:
                continue
            p = ridge_predict(xrows.loc[tr.index], tr.surprise, xrows.loc[[i]], alpha=len(tr) * penalty)[0]
            preds[i] = weight * p
        return preds

    # Impostazioni fisse, prese dal modello del PIL di Shapiro (penalità 1 × n, peso 0,25):
    # con circa 100 indagini trimestrali, sceglierle sui dati porterebbe a sovradattamento.
    best = SETTINGS
    preds = run(*best, list(tab.index))
    history = []
    for i, adj in preds.items():
        if bench_col:  # riferimento = ultimo dato noto all'indagine (il quadrante mostra la direzione)
            bench = xrows[bench_col][i]
        else:
            bench = bench_fixed if bench_fixed is not None else tab.lt_value[i]
        history.append(dict(date=str(tab.origin[i]), target_period=str(tab.target[i]), consensus=round(tab.consensus[i], 3),
                            predicted_surprise=round(adj, 3), value=round(tab.consensus[i] + adj, 3),
                            benchmark=None if np.isnan(bench) else round(float(bench), 3),
                            actual=None if np.isnan(tab.actual[i]) else round(float(tab.actual[i]), 3)))
    history = [h for h in history if h["benchmark"] is not None]
    scale = dial(history)
    test = [h for h in history if h["actual"] is not None and h["date"] >= "2012-01"]
    calm = [h for h in test if not h["target_period"][:4] in ("2020", "2021", "2022", "2023")]
    stats = dict(period=f"{test[0]['date']} – {test[-1]['date']}", n=len(test),
                 rmse_model=rmse([h["value"] - h["actual"] for h in test]),
                 rmse_consensus=rmse([h["consensus"] - h["actual"] for h in test]),
                 rmse_model_ex_2020_2023=rmse([h["value"] - h["actual"] for h in calm]),
                 rmse_consensus_ex_2020_2023=rmse([h["consensus"] - h["actual"] for h in calm]),
                 penalty=best[0], weight=best[1])
    return dict(id=name, title=title, unit=unit, target=target_text, family="consensus", benchmark_label=bench_label,
                history=history, scale=scale, backtest=stats,
                method=f"Media SPF della BCE più una Ridge sulla sorpresa del consensus (penalità {best[0]} × n, "
                       f"peso {best[1]}, gli stessi del modello del PIL di Shapiro), con pochi indicatori scelti a priori. "
                       "Il 2020 è escluso dall'addestramento.")


# ---------------------------------------------------------------- 3) nowcast del PIL del trimestre in corso
def gdp_level():
    s = eurostat("namq_10_gdp", dict(unit="CLV_I20", s_adj="SCA", na_item="B1GQ"), ["EA"])["EA"]
    return s


def gdp_nowcast(panel, data):
    """Bridge regression Ridge: un modello per ciascun mese del trimestre (1°, 2°, 3°)."""
    gdp = gdp_level()
    qoq = (100 * (gdp / gdp.shift(1) - 1)).dropna()
    surveys = ["esi", "conf_industry", "conf_services", "conf_consumers", "conf_retail", "conf_construction",
               "prod_expect", "order_books", "eei", "unemp_expect"]
    hard = {k: data[k]["EA"] for k in ("ip_total", "retail", "construction") if k in data}
    # indici di livello per le variazioni trimestrali dei dati "hard"
    levels = {}
    for k, filt in {"ip_total": ("sts_inpr_m", dict(unit="I21", s_adj="SCA", indic_bt="PRD", nace_r2="B-D")),
                    "retail": ("sts_trtu_m", dict(unit="I21", s_adj="SCA", indic_bt="VOL_SLS", nace_r2="G47")),
                    "construction": ("sts_copr_m", dict(unit="I21", s_adj="SCA", indic_bt="PRD", nace_r2="F"))}.items():
        levels[k] = eurostat(filt[0], filt[1], ["EA"])["EA"]
    feats = {}
    for t in panel.index:
        q = t.asfreq("Q")
        m_in_q = (t.month - 1) % 3 + 1
        row = {"month_in_quarter": m_in_q}
        months_q = [m for m in pd.period_range(q.asfreq("M", "start"), t, freq="M")]
        prev_q = pd.period_range((q - 1).asfreq("M", "start"), (q - 1).asfreq("M", "end"), freq="M")
        for k in surveys:  # media del trimestre a oggi e variazione sul trimestre precedente
            s = data[k]["EA"]
            cur = s.reindex(months_q).mean()
            prv = s.reindex(prev_q).mean()
            row[f"{k}_qtd"], row[f"{k}_chg"] = cur, cur - prv
        for k, lev in levels.items():  # crescita dei mesi già pubblicati rispetto al trimestre prima
            last_pub = t - LAG[k]
            avail = lev[lev.index <= last_pub]
            cur_m = [m for m in months_q if m in avail.index]
            if cur_m:
                row[f"{k}_qtd"] = 100 * (avail.reindex(cur_m).mean() / avail.reindex(prev_q).mean() - 1)
            else:
                pq = pd.period_range((q - 2).asfreq("M", "start"), (q - 2).asfreq("M", "end"), freq="M")
                row[f"{k}_qtd"] = 100 * (avail.reindex(prev_q).mean() / avail.reindex(pq).mean() - 1)
        # PIL del trimestre precedente: noto dalla stima flash, un mese dopo la fine del trimestre
        known_q = (t - 1).asfreq("Q") - 1 if m_in_q == 1 else q - 1
        row["gdp_prev"] = qoq.get(known_q, np.nan)
        row["target_q"] = q
        feats[t] = row
    f = pd.DataFrame.from_dict(feats, orient="index")
    f["actual"] = [qoq.get(q, np.nan) for q in f.target_q]
    lt = ecb("SPF", "Q.U2.RGDP.POINT.LT.Q.AVG")
    rows, alphas = [], {}
    xcols = [c for c in f.columns if c not in ("month_in_quarter", "target_q", "actual")]
    for t in f.index:
        if t.year < 2005:
            continue
        m = f.month_in_quarter[t]
        # stessa posizione nel trimestre, risultati già pubblicati (flash a fine mese successivo), 2020 escluso
        tr = f[(f.month_in_quarter == m) & f.actual.notna() & (f.target_q.map(lambda q: q.asfreq("M", "end") + 1) <= t)
               & (f.target_q.map(lambda q: q.year) != 2020) & (f.index.year >= 1999)]
        if len(tr) < 40:
            continue
        key = (m, t.year)
        if key not in alphas:
            alphas[key] = choose_alpha(tr[xcols], tr.actual, folds=3, size=12, gap=1)
        pred = float(ridge_predict(tr[xcols], tr.actual, f.loc[[t], xcols], alphas[key])[0])
        lt_g = lt.get(t.asfreq("Q"), lt[lt.index <= t.asfreq("Q")].iloc[-1] if len(lt[lt.index <= t.asfreq("Q")]) else np.nan)
        bench = 100 * ((1 + lt_g / 100) ** 0.25 - 1)
        mean_hist = f[(f.index <= t) & f.actual.notna() & (f.target_q.map(lambda q: q.asfreq("M", "end") + 1) <= t)
                      & (f.month_in_quarter == m)].actual.mean()
        rows.append(dict(date=str(t), target_period=str(f.target_q[t]), month_in_quarter=int(m), value=round(pred, 3),
                         benchmark=round(float(bench), 3), naive_prev=None if np.isnan(f.gdp_prev[t]) else round(float(f.gdp_prev[t]), 3),
                         naive_mean=round(float(mean_hist), 3),
                         actual=None if np.isnan(f.actual[t]) else round(float(f.actual[t]), 3)))
    scale = dial(rows)
    test = [r for r in rows if r["actual"] is not None and r["date"] >= "2012-01" and not r["target_period"].startswith("2020")]
    stats = dict(period=f"{test[0]['date']} – {test[-1]['date']} (2020 escluso)", n=len(test),
                 rmse_model=rmse([r["value"] - r["actual"] for r in test]),
                 rmse_prev_quarter=rmse([(r["naive_prev"] if r["naive_prev"] is not None else np.nan) - r["actual"] for r in test]),
                 rmse_mean=rmse([r["naive_mean"] - r["actual"] for r in test]))
    calm = [r for r in test if r["target_period"][:4] not in ("2021",)]
    stats["rmse_model_ex_2021"] = rmse([r["value"] - r["actual"] for r in calm])
    stats["rmse_mean_ex_2021"] = rmse([r["naive_mean"] - r["actual"] for r in calm])
    by_m = {}
    for m in (1, 2, 3):
        tm = [r for r in test if r["month_in_quarter"] == m]
        by_m[m] = rmse([r["value"] - r["actual"] for r in tm])
    stats["rmse_by_month_in_quarter"] = by_m
    return dict(id="gdp_nowcast", title="PIL del trimestre in corso", unit="% t/t", target="PIL reale, variazione sul trimestre precedente",
                family="direct", benchmark_label="Crescita potenziale (attese SPF di lungo periodo)", history=rows,
                scale=scale, backtest=stats, qoq=qoq,
                method="Bridge regression Ridge: medie delle indagini UE nel trimestre, mesi già pubblicati di produzione "
                       "industriale, vendite e costruzioni, PIL del trimestre precedente. Un modello per ciascun mese del "
                       "trimestre, penalità scelta ogni anno, 2020 escluso.")


def first_release_check(nowcast):
    """Confronto con la prima stima pubblicata (vintage Eurostat dal 2014)."""
    import json
    from urllib.parse import urlencode
    from sources import EUROSTAT, _jsonstat, fetch, to_period
    params = [("format", "JSON"), ("lang", "EN"), ("s_adj", "SCA")] + [("geo", g) for g in ("EA21", "EA20", "EA19", "EA")]
    try:
        df = _jsonstat(json.loads(fetch(EUROSTAT + "ei_na_q_vtg?" + urlencode(params))))
    except Exception:  # noqa: BLE001
        return None
    if df.empty:
        return None
    df["q"] = df.time.map(to_period)
    first = {}
    for rev, g in sorted(df.groupby("revdate"), key=lambda kv: kv[0]):
        g = g.groupby("q")["value"].mean().sort_index()  # una sola area per vintage
        last = g.index[-1]
        if last not in first and (last - 1) in g.index:
            first[last] = 100 * (g[last] / g[last - 1] - 1)
    pairs = [(r["value"], first.get(pd.Period(r["target_period"], "Q")), r["actual"]) for r in nowcast["history"]
             if r["actual"] is not None and not r["target_period"].startswith("2020")]
    pairs = [p for p in pairs if p[1] is not None]
    if not pairs:
        return None
    return dict(n=len(pairs), quarters=len({round(b, 6) for _, b, _ in pairs}),
                rmse_vs_first=rmse([a - b for a, b, _ in pairs]), rmse_vs_latest=rmse([a - c for a, _, c in pairs]),
                mean_abs_revision=float(np.mean([abs(c - b) for _, b, c in pairs])))


def build(data, months):
    panel = info_panel(data, months)
    out = []
    out.append(inflation_3m(panel))
    # inflazione a 12 mesi: consensus SPF (orizzonte mobile a 12 mesi) + Ridge
    t_infl = spf_table("M.U2.HICP.POINT.P12M.Q.AVG", "M", "Q.U2.HICP.POINT.LT.Q.AVG", 12)
    out.append(consensus_model(
        "inflation_12m", t_infl, data["hicp_total"]["EA"], 0, panel,
        ["hicp_total", "hicp_tot_x_nrg_food", "brent_eur", "exp_consumers", "exp_industry", "unemployment"],
        "Inflazione fra 12 mesi", "% a/a", "HICP totale a/a, 12 mesi dopo l'ultimo dato noto all'indagine", "Obiettivo BCE 2%",
        bench_fixed=2.0))
    # PIL a un anno: consensus SPF (crescita a/a del trimestre obiettivo) + Ridge
    t_gdp = spf_table("Q.U2.RGDP.POINT.P9M.Q.AVG", "Q", "Q.U2.RGDP.POINT.LT.Q.AVG", 9)
    out.append(consensus_model(
        "gdp_1y", t_gdp, data["gdp"]["EA"], 1, panel,
        ["gdp", "esi", "conf_consumers", "unemployment", "ciss", "loans_firms"],
        "PIL fra un anno", "% a/a", "PIL reale a/a nel trimestre obiettivo della SPF", "Crescita potenziale (attese SPF di lungo periodo)"))
    # disoccupazione a 12 mesi: consensus SPF + Ridge
    t_u = spf_table("M.U2.UNEM.POINT.P12M.Q.AVG", "M", "Q.U2.UNEM.POINT.LT.Q.AVG", 11)
    out.append(consensus_model(
        "unemployment_12m", t_u, data["unemployment"]["EA"], 1, panel,
        ["unemployment", "unemp_expect", "eei", "esi", "gdp"],
        "Disoccupazione fra 12 mesi", "%", "Tasso di disoccupazione 12 mesi dopo l'ultimo dato noto all'indagine",
        "Disoccupazione all'ultimo dato noto", bench_col="unemployment"))
    now = gdp_nowcast(panel, data)
    now.pop("qoq")
    check = first_release_check(now)
    if check:
        now["backtest"]["first_release"] = check
    out.append(now)
    # Per la disoccupazione un valore SOTTO l'equilibrio è "caldo": il quadrante si legge al contrario.
    for b in out:
        b["hot_when"] = "low" if b["id"] == "unemployment_12m" else "high"
        latest = b["history"][-1]
        b["latest"] = latest
    return out
