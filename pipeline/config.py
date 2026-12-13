"""Elenco delle serie della dashboard area euro.

Ogni voce dice da dove arriva la serie, come trasformarla e in quale scheda va.
- transform: "yoy" = variazione % sullo stesso periodo dell'anno prima (da un indice);
             "diff" = variazione in punti sullo stesso periodo dell'anno prima (per tassi con un trend);
             "level" = il valore così com'è (tassi, saldi delle indagini).
- invert: True se un valore alto significa "meno pressione" (es. disoccupazione),
          così nella heatmap il rosso vuol dire sempre "più caldo / più teso".
- inflation: True per i tassi di inflazione, che la heatmap confronta con un livello
             coerente con l'obiettivo del 2% (vedi heatmap.py).
- geos: "all" = area euro + DE, FR, IT, ES; "EA" = solo area euro.
"""

ALL = ["EA", "DE", "FR", "IT", "ES"]
AREA_NAMES = {"EA": "Area euro", "DE": "Germania", "FR": "Francia", "IT": "Italia", "ES": "Spagna"}
TABS = {"inflation": "Inflazione", "activity": "Attività reale", "labor": "Lavoro", "finance": "Finanza e credito"}


def hicp(code, label):
    return dict(id=f"hicp_{code.lower()}", tab="inflation", group="Prezzi al consumo (HICP)", label=label,
                src=("eurostat", "prc_hicp_minr", dict(unit="RCH_A", coicop18=code)), transform="level",
                inflation=True, geos="all", freq="M")


def es(id_, tab, group, label, dataset, filters, transform="yoy", geos="all", freq="M", **kw):
    return dict(id=id_, tab=tab, group=group, label=label, src=("eurostat", dataset, filters),
                transform=transform, geos=geos, freq=freq, **kw)


def survey(id_, tab, group, label, dataset, indic, **kw):
    return es(id_, tab, group, label, dataset, dict(indic=indic, s_adj="SA"), transform="level", **kw)


SERIES = [
    # ---------------- Inflazione ----------------
    hicp("TOTAL", "HICP totale"),
    hicp("TOT_X_NRG_FOOD", "Core (esclusi energia e alimentari)"),
    hicp("SERV", "Servizi"),
    hicp("IGD_NNRG", "Beni industriali non energetici"),
    hicp("NRG", "Energia"),
    hicp("FOOD", "Alimentari, alcol e tabacchi"),
    hicp("FOOD_P", "Alimentari trasformati"),
    hicp("FOOD_NP", "Alimentari non trasformati"),
    hicp("SERV_HOUS", "Servizi: abitazione"),
    hicp("SERV_TRA", "Servizi: trasporti"),
    hicp("SERV_REC", "Servizi: ricreativi e personali"),
    hicp("SERV_COM", "Servizi: comunicazioni"),
    hicp("SERV_MSC", "Servizi: vari"),
    es("ppi_total", "inflation", "Prezzi alla produzione e import", "Prezzi alla produzione (industria)",
       "sts_inppd_m", dict(unit="I21", s_adj="NSA", indic_bt="PRC_PRR_DOM", nace_r2="B-E36")),
    es("ppi_consumer", "inflation", "Prezzi alla produzione e import", "Prezzi alla produzione: beni di consumo",
       "sts_inppd_m", dict(unit="I21", s_adj="NSA", indic_bt="PRC_PRR_DOM", nace_r2="MIG_COG")),
    es("ppi_intermediate", "inflation", "Prezzi alla produzione e import", "Prezzi alla produzione: beni intermedi",
       "sts_inppd_m", dict(unit="I21", s_adj="NSA", indic_bt="PRC_PRR_DOM", nace_r2="MIG_ING")),
    es("ppi_energy", "inflation", "Prezzi alla produzione e import", "Prezzi alla produzione: energia",
       "sts_inppd_m", dict(unit="I21", s_adj="NSA", indic_bt="PRC_PRR_DOM", nace_r2="MIG_NRG")),
    es("import_prices", "inflation", "Prezzi alla produzione e import", "Prezzi all'importazione (industria)",
       "sts_inpi_m", dict(unit="I21", s_adj="NSA", indic_bt="PRC_IMP", cpa2_1="CPA_B-E36")),
    dict(id="brent_eur", tab="inflation", group="Prezzi alla produzione e import", label="Petrolio Brent in euro",
         src=("brent_eur",), transform="yoy", geos="EA", freq="M"),
    es("gdp_deflator", "inflation", "Costi e salari", "Deflatore del PIL", "namq_10_gdp",
       dict(unit="PD_PCH_SM_NAC", s_adj="SCA", na_item="B1GQ"), transform="level", freq="Q", inflation=True),
    es("lci_wages", "inflation", "Costi e salari", "Costo del lavoro: salari e stipendi", "lc_lci_r2_q",
       dict(unit="PCH_SM", s_adj="SCA", nace_r2="B-S", lcstruct="D11"), transform="level", freq="Q"),
    es("ulc", "inflation", "Costi e salari", "Costo del lavoro per unità di prodotto", "namq_10_lp_ulc",
       dict(unit="PCH_SM", s_adj="SCA", na_item="NULC_PER"), transform="level", freq="Q"),
    es("house_prices", "inflation", "Costi e salari", "Prezzi delle abitazioni", "prc_hpi_q",
       dict(unit="RCH_A", purchase="TOTAL"), transform="level", freq="Q"),
    survey("exp_consumers", "inflation", "Aspettative di prezzo (indagini UE)", "Famiglie: prezzi nei prossimi 12 mesi",
           "ei_bsco_m", "BS-PT-NY"),
    survey("exp_industry", "inflation", "Aspettative di prezzo (indagini UE)", "Industria: prezzi di vendita attesi",
           "ei_bsin_m_r2", "BS-ISPE"),
    survey("exp_services", "inflation", "Aspettative di prezzo (indagini UE)", "Servizi: prezzi attesi",
           "ei_bsse_m_r2", "BS-PE3M"),
    survey("exp_retail", "inflation", "Aspettative di prezzo (indagini UE)", "Commercio: prezzi attesi",
           "ei_bsrt_m_r2", "BS-RPE"),
    # ---------------- Attività reale ----------------
    es("gdp", "activity", "Conti nazionali", "PIL reale", "namq_10_gdp", dict(unit="CLV_I20", s_adj="SCA", na_item="B1GQ"), freq="Q"),
    es("consumption", "activity", "Conti nazionali", "Consumi delle famiglie", "namq_10_gdp", dict(unit="CLV_I20", s_adj="SCA", na_item="P31_S14_S15"), freq="Q"),
    es("investment", "activity", "Conti nazionali", "Investimenti fissi lordi", "namq_10_gdp", dict(unit="CLV_I20", s_adj="SCA", na_item="P51G"), freq="Q"),
    es("exports", "activity", "Conti nazionali", "Esportazioni", "namq_10_gdp", dict(unit="CLV_I20", s_adj="SCA", na_item="P6"), freq="Q"),
    es("ip_total", "activity", "Produzione e vendite", "Produzione industriale", "sts_inpr_m", dict(unit="I21", s_adj="SCA", indic_bt="PRD", nace_r2="B-D")),
    es("ip_manuf", "activity", "Produzione e vendite", "Produzione manifatturiera", "sts_inpr_m", dict(unit="I21", s_adj="SCA", indic_bt="PRD", nace_r2="C")),
    es("ip_capital", "activity", "Produzione e vendite", "Produzione di beni strumentali", "sts_inpr_m", dict(unit="I21", s_adj="SCA", indic_bt="PRD", nace_r2="MIG_CAG")),
    es("construction", "activity", "Produzione e vendite", "Produzione nelle costruzioni", "sts_copr_m", dict(unit="I21", s_adj="SCA", indic_bt="PRD", nace_r2="F")),
    es("retail", "activity", "Produzione e vendite", "Vendite al dettaglio (volume)", "sts_trtu_m", dict(unit="I21", s_adj="SCA", indic_bt="VOL_SLS", nace_r2="G47")),
    survey("esi", "activity", "Indagini UE", "Sentiment economico (ESI)", "ei_bssi_m_r2", "BS-ESI-I"),
    survey("conf_industry", "activity", "Indagini UE", "Fiducia industria", "ei_bssi_m_r2", "BS-ICI-BAL"),
    survey("conf_services", "activity", "Indagini UE", "Fiducia servizi", "ei_bssi_m_r2", "BS-SCI-BAL"),
    survey("conf_consumers", "activity", "Indagini UE", "Fiducia consumatori", "ei_bssi_m_r2", "BS-CSMCI-BAL"),
    survey("conf_retail", "activity", "Indagini UE", "Fiducia commercio", "ei_bssi_m_r2", "BS-RCI-BAL"),
    survey("conf_construction", "activity", "Indagini UE", "Fiducia costruzioni", "ei_bssi_m_r2", "BS-CCI-BAL"),
    survey("prod_expect", "activity", "Indagini UE", "Industria: produzione attesa", "ei_bsin_m_r2", "BS-IPE"),
    survey("order_books", "activity", "Indagini UE", "Industria: ordini", "ei_bsin_m_r2", "BS-IOB"),
    es("capacity", "activity", "Indagini UE", "Utilizzo della capacità produttiva", "ei_bsin_q_r2",
       dict(indic="BS-ICU-PC", s_adj="SA"), transform="level", freq="Q"),
    # ---------------- Lavoro ----------------
    es("unemployment", "labor", "Disoccupazione", "Tasso di disoccupazione", "une_rt_m",
       dict(unit="PC_ACT", s_adj="SA", sex="T", age="TOTAL"), transform="level", invert=True),
    es("unemployment_youth", "labor", "Disoccupazione", "Disoccupazione giovanile (<25)", "une_rt_m",
       dict(unit="PC_ACT", s_adj="SA", sex="T", age="Y_LT25"), transform="level", invert=True),
    survey("unemp_expect", "labor", "Disoccupazione", "Famiglie: disoccupazione attesa", "ei_bsco_m", "BS-UE-NY", invert=True),
    es("employment", "labor", "Occupazione", "Occupati (contabilità nazionale)", "namq_10_a10_e",
       dict(unit="PCH_SM_PER", s_adj="SCA", nace_r2="TOTAL", na_item="EMP_DC"), transform="level", freq="Q"),
    es("employment_rate", "labor", "Occupazione", "Tasso di occupazione 15-64 (var. a/a, punti)", "lfsi_emp_q",
       dict(unit="PC_POP", s_adj="SA", sex="T", age="Y15-64", indic_em="EMP_LFS"), transform="diff", freq="Q"),
    es("activity_rate", "labor", "Occupazione", "Tasso di attività 15-64 (var. a/a, punti)", "lfsi_emp_q",
       dict(unit="PC_POP", s_adj="SA", sex="T", age="Y15-64", indic_em="ACT"), transform="diff", freq="Q"),
    survey("eei", "labor", "Occupazione", "Aspettative di occupazione (EEI)", "ei_bsee_m_r2", "BS-EEI-I"),
    es("vacancy_rate", "labor", "Domanda di lavoro e salari", "Tasso di posti vacanti", "jvs_q_r21",
       dict(indic_em="JVR", s_adj="NSA", sizeclas="TOTAL", nace_r2_1="B-T"), transform="level", freq="Q"),
    es("lci_total", "labor", "Domanda di lavoro e salari", "Costo orario del lavoro", "lc_lci_r2_q",
       dict(unit="PCH_SM", s_adj="SCA", nace_r2="B-S", lcstruct="D1_D4_MD5"), transform="level", freq="Q"),
    es("productivity", "labor", "Domanda di lavoro e salari", "Produttività per ora lavorata", "namq_10_lp_ulc",
       dict(unit="PCH_SM", s_adj="SCA", na_item="RLPR_HW"), transform="level", freq="Q"),
    # ---------------- Finanza e credito ----------------
    dict(id="deposit_rate", tab="finance", group="Tassi", label="Tasso sui depositi BCE",
         src=("ecb", "FM", "D.U2.EUR.4F.KR.DFR.LEV"), transform="level", geos="EA", freq="M"),
    dict(id="yield_2y", tab="finance", group="Tassi", label="Rendimento 2 anni (curva AAA)",
         src=("ecb", "YC", "B.U2.EUR.4F.G_N_A.SV_C_YM.SR_2Y"), transform="level", geos="EA", freq="M"),
    dict(id="yield_10y", tab="finance", group="Tassi", label="Rendimento titoli di Stato 10 anni",
         src=("ecb_country", "IRS", "M.{c}.L.L40.CI.0000.EUR.N.Z"), transform="level", geos="all", freq="M"),
    dict(id="spread_bund", tab="finance", group="Tassi", label="Spread 10 anni sul Bund",
         src=("spread",), transform="level", geos="all", freq="M"),
    dict(id="rate_firms", tab="finance", group="Credito", label="Tasso sui prestiti alle imprese",
         src=("ecb_country", "MIR", "M.{c}.B.A2A.A.R.A.2240.EUR.N"), transform="level", geos="all", freq="M"),
    dict(id="rate_mortgage", tab="finance", group="Credito", label="Tasso sui mutui casa",
         src=("ecb_country", "MIR", "M.{c}.B.A2C.AM.R.A.2250.EUR.N"), transform="level", geos="all", freq="M"),
    dict(id="loans_firms", tab="finance", group="Credito", label="Prestiti alle imprese (crescita a/a)",
         src=("ecb", "BSI", "M.U2.Y.U.A20T.A.I.U2.2240.Z01.A"), transform="level", geos="EA", freq="M"),
    dict(id="loans_households", tab="finance", group="Credito", label="Prestiti alle famiglie (crescita a/a)",
         src=("ecb", "BSI", "M.U2.Y.U.A20T.A.I.U2.2250.Z01.A"), transform="level", geos="EA", freq="M"),
    dict(id="m3", tab="finance", group="Credito", label="Moneta M3 (crescita a/a)",
         src=("ecb", "BSI", "M.U2.Y.V.M30.X.I.U2.2300.Z01.A"), transform="level", geos="EA", freq="M"),
    dict(id="ciss", tab="finance", group="Stress e cambio", label="Stress finanziario (CISS)",
         src=("ecb_country", "CISS", "D.{c}.Z0Z.4F.EC.SS_CIN.IDX"), transform="level", geos="all", freq="M"),
    dict(id="neer", tab="finance", group="Stress e cambio", label="Cambio effettivo nominale dell'euro",
         src=("ecb", "EXR", "M.E03.EUR.EN00.A"), transform="yoy", geos="EA", freq="M"),
]
