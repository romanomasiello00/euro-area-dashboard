# Barometro economico dell'area euro: come funziona e perché è fatto così

Dati aggiornati al 13 dicembre 2026.

## 1. Da dove nasce

Il progetto replica per l'area euro la **Economic Data Dashboard** di **Adam Hale Shapiro** (https://adamshap.github.io/data-dashboard/).

Shapiro è Vice President, Macro Analysis and Economic Geography, alla Federal Reserve Bank of San Francisco. Studia inflazione, formazione dei prezzi ed economia sanitaria (sito: https://adam-hale-shapiro.com/). Sullo stesso sito pubblica altre due app: l'indice ISMI, che misura se gli shock di inflazione si stanno rafforzando o spegnendo nelle categorie di spesa, e la scomposizione dell'inflazione PCE in componenti di domanda e di offerta. Quest'ultima nasce dal suo paper "Decomposing Supply and Demand Driven Inflation" (FRBSF WP 2022-18). Un altro suo lavoro utile qui è "A Simple Framework to Monitor Inflation" (WP 2020-29).

La sua dashboard dichiara di essere indipendente dalla Fed di San Francisco e dal Federal Reserve System. Questa versione è indipendente anche da lui: riprende l'idea e alcuni metodi, ma dati, codice e scelte sono nostri.

## 2. Come funziona l'originale (USA)

Ricostruito leggendo il codice del repository `adamshap/data-dashboard` (versione del 12 dicembre 2026).

- **Architettura.** Sito statico su GitHub Pages. Script Python lanciati da GitHub Actions scaricano i dati (FRED, BEA, BLS, Fed regionali), stimano i modelli e scrivono file JSON. Il browser legge solo quei JSON.
- **Heatmap.** Centinaia di indicatori, in crescita a/a dove ha senso. Il colore misura la distanza dalla media **2016–2019** in deviazioni standard.
- **Barometro dell'inflazione.** XGBoost che prevede l'inflazione PCE totale a/a **tre mesi dopo**. Usa tutti gli indicatori con 12 ritardi mensili e i ritardi di pubblicazione di ciascuna fonte. È stimato su finestra crescente dal 1985 e ritarato ogni gennaio.
- **PIL del trimestre in corso e PIL a un anno.** "Consensus + correzione": il consensus è la mediana della Survey of Professional Forecasters della Fed di Philadelphia. Una Ridge stima di quanto quel consensus sbaglierà rispetto alla **prima pubblicazione** del PIL. Le prime pubblicazioni vengono dal Real-Time Data Set della Philadelphia Fed. Le impostazioni sono fisse (penalità 1 × n osservazioni, peso della correzione 0,25) e il 2020 è escluso. Nelle ultime settimane prima del dato, la correzione si applica a GDPNow.
- **Altri barometri.** Attività reale, salari (ECI), tensione del mercato del lavoro (posti vacanti/disoccupati) e consumi usano XGBoost diretto. I payroll usano il consensus dei calendari economici più XGBoost.
- **Riferimenti dei quadranti.** 2% per l'inflazione, crescita potenziale del CBO per il PIL, V/U = 1 per il lavoro.

## 3. Cosa fa questa versione

Copre l'area euro con **66 indicatori** in quattro schede (inflazione, attività reale, lavoro, finanza e credito). Le heatmap si leggono per **area euro, Germania, Francia, Italia e Spagna**. Ci sono poi **cinque barometri** per l'area euro.

```
ea-dashboard/
  pipeline/
    sources.py      scaricamento da Eurostat, BCE e FRED, con cache
    config.py       elenco delle 66 serie: fonte, trasformazione, scheda
    data.py         carica tutto e calcola variazioni a/a
    heatmap.py      normalità storica e z-score
    barometers.py   i cinque modelli e le prove fuori campione
    archive.py      archivio real-time dei dati e delle previsioni
    build.py        esegue tutto e scrive site/data/*.json
  site/
    index.html      la dashboard (HTML, CSS e JavaScript in un file)
    data/           heatmap.json, barometers.json, history.json, meta.json
  archive/
    vintages/       un file .json.gz per ogni giorno in cui qualche dato è cambiato
    forecasts.csv   le previsioni dei barometri, una riga per giorno
  .github/workflows/update.yml   aggiornamento automatico e pubblicazione
  requirements.txt
```

**Come si usa:**

```
pip install -r requirements.txt
python pipeline/build.py                 # circa 2 minuti, quasi tutto per i modelli
python pipeline/build.py --skip-models   # solo dati e heatmap, pochi secondi
cd site && python -m http.server 8000    # poi apri http://localhost:8000
```

Su GitHub conviene creare un repository e attivare Pages (Settings, Pages, Source: GitHub Actions). Il workflow aggiorna i dati nei giorni feriali due volte al giorno e ripubblica il sito.

## 4. I dati

Tutte le fonti sono gratuite e ufficiali, senza chiavi API:
- **Eurostat:** HICP, prezzi alla produzione e import, conti nazionali, produzione, vendite, lavoro, indagini della Commissione;
- **BCE:** tassi, curve, CISS, credito, cambio, Survey of Professional Forecasters;
- **FRED:** prezzo del Brent in dollari, convertito in euro col cambio BCE.

Tre cose che il controllo dei dati ha fatto emergere, e che il codice già gestisce:

- **Dal 2026 l'HICP segue la nuova classificazione ECOICOP 2** (dataset `prc_hicp_minr`). Il vecchio `prc_hicp_midx` si ferma a dicembre 2025.
- **L'area euro ha 21 paesi** (codice EA21, con la Bulgaria). Alcune serie esistono solo come EA20 o EA. `sources.py` sceglie in automatico la versione più aggiornata.
- **Mancano alcune serie.** Eurostat non pubblica per l'area euro un indice mensile della produzione nei servizi. I prezzi all'importazione ci sono solo per la Germania. L'occupazione da contabilità nazionale manca per la Francia.

**Ritardi di pubblicazione usati dai modelli.** Indicano i mesi tra la fine del periodo e la fine del mese di pubblicazione:

| Ritardo | Serie |
|---|---|
| 0 | HICP flash (totale, core, servizi, beni, energia, alimentari), indagini UE, tassi, CISS, Brent, cambio |
| 1 | disoccupazione, PIL (stima flash), prestiti e M3 |
| 2 | produzione industriale, costruzioni, vendite, prezzi alla produzione, tassi bancari, occupazione |
| 3 | componenti del PIL, costo del lavoro, posti vacanti, deflatore |

Le indagini UE sulla capacità produttiva escono nel primo mese del trimestre di riferimento.

## 5. La heatmap: perché la "normalità" non è il 2016–2019

Per gli Stati Uniti il 2016–2019 è un buon riferimento: disoccupazione intorno al 4%, inflazione vicina al 2%. **Per l'area euro no.**

| Media 2016–2019 | Area euro |
|---|---|
| Inflazione totale | 1,18% |
| Inflazione core | 0,97% (deviazione standard 0,17) |
| Tasso BCE sui depositi | −0,40% |
| Disoccupazione | 8,7% (Italia 10,9%, Spagna 16,6%) |

Con quella base, l'inflazione core di oggi (2,4%) risulterebbe **8,4 deviazioni standard sopra la norma**. Lo stesso accadrebbe a qualunque inflazione coerente con l'obiettivo BCE.

Le scelte fatte qui:
- **Base 2002–2019.** Copre due cicli completi, inclusa la crisi del debito sovrano.
- **Per i tassi di inflazione, la media viene spostata** in modo che l'inflazione totale "normale" sia esattamente il 2%. Lo spostamento si calcola per ogni area: area euro +0,33 punti, Germania +0,48, Francia +0,45, Italia +0,28, Spagna +0,01. Con questa base l'inflazione core di oggi è a +1,5 deviazioni standard: alta, ma non assurda.
- **Per i tassi con un trend strutturale** (tasso di occupazione e di attività) si usa la variazione a/a, non il livello.
- **Per disoccupazione e attese di disoccupazione il colore è invertito.** Il rosso significa sempre "più caldo", cioè un mercato del lavoro più teso.

Un limite resta: la disoccupazione è scesa in modo strutturale (Germania dopo le riforme Hartz, Spagna e Italia dopo il 2014). Per questo oggi risulta "tesa" anche rispetto al 2002–2019.

## 6. I cinque barometri

Ogni barometro mostra una previsione, un riferimento e un quadrante. La lancetta misura la distanza dal riferimento, scalata tra il 5° e il 95° percentile delle distanze storiche. Shapiro usa minimo e massimo, ma qui il 2020 schiaccerebbe tutto il resto al centro.

Tutte le prove sono **fuori campione**: ogni previsione storica usa solo dati pubblicati a quella data, con i ritardi della sezione 4. Il periodo di prova parte dal 2012.

### Famiglia 1: consensus SPF + correzione Ridge (come il PIL di Shapiro)

La SPF della BCE pubblica le medie dei previsori per orizzonti "mobili": inflazione e disoccupazione 12 mesi dopo l'ultimo dato, PIL a/a tre trimestri avanti. Per ogni indagine dal 1999, una Ridge stima la sorpresa (valore effettivo meno consensus). Usa 5 o 6 indicatori scelti a priori, noti a fine mese prima dell'indagine.

Le impostazioni sono **le stesse di Shapiro: penalità 1 × n e peso 0,25**. Ho provato prima a sceglierle sui dati fino al 2011. Con circa 50 indagini disponibili, la scelta si adattava al rumore e peggiorava le previsioni dopo il 2012. Il 2020 è escluso dall'addestramento.

| Barometro | Errore medio (RMSE) modello | RMSE consensus | Esclusi 2020–23: modello | Esclusi 2020–23: consensus |
|---|---|---|---|---|
| Inflazione fra 12 mesi | 2,22 | 2,22 | 0,82 | 0,74 |
| PIL fra un anno | 2,28 | 2,30 | 0,67 | 0,69 |
| Disoccupazione fra 12 mesi | 0,73 | 0,69 | 0,55 | 0,51 |

**Lettura onesta:** nell'area euro il consensus SPF a un anno è difficile da battere.
- Per il PIL la correzione aiuta di poco.
- Per inflazione e disoccupazione peggiora un po', soprattutto nei periodi tranquilli.
- La dashboard mostra sempre consensus e correzione separati, così si vede quanto pesa il modello.

Il riferimento del quadrante è il 2% per l'inflazione e la crescita di lungo periodo attesa dalla SPF per il PIL. Per la disoccupazione è il livello noto all'indagine, così la lancetta indica la direzione attesa.

### Famiglia 2: modelli diretti

**Inflazione fra 3 mesi** (lo stesso orizzonte del barometro attuale di Shapiro):
- **Metodo:** Ridge sulla variazione attesa dell'inflazione totale, con tutti gli indicatori dell'area euro in livello e in variazione a 3 e 12 mesi. Finestra crescente dal 1999, penalità scelta ogni gennaio con tre finestre di validazione cronologiche, come fa lui.
- **RMSE:** Ridge 0,79; "inflazione invariata" 0,84; gradient boosting (l'equivalente di XGBoost in scikit-learn) 0,84.
- **Conclusione:** qui gli alberi non battono neppure il modello ingenuo, la Ridge sì. È il motivo per cui questa versione usa la Ridge al posto di XGBoost.

**PIL del trimestre in corso:**
- **Metodo:** bridge regression Ridge. Usa le medie delle indagini UE nel trimestre, i mesi già pubblicati di produzione industriale, vendite e costruzioni, e il PIL del trimestre precedente. C'è un modello per ciascun mese del trimestre, come Shapiro allinea le sue stime.
- **RMSE, 165 previsioni:** modello 0,38; media storica 0,46; "come il trimestre prima" 0,94.
- **Escludendo il 2021,** modello (0,35) e media storica (0,34) quasi si equivalgono.
- **Prima stima contro dati rivisti:** i vintage Eurostat (46 trimestri dal 2015) mostrano una revisione media di **0,23 punti** tra prima stima e dato attuale. È quasi quanto l'errore del modello: il PIL trimestrale dell'area euro è molto rumoroso, anche per i conti delle multinazionali in Irlanda.

### Letture attuali (13 dicembre 2026)

| Barometro | Lettura |
|---|---|
| Inflazione | 3,7% a novembre (core 2,4%, servizi 3,1%, energia +18%) |
| Fra 3 mesi (marzo 2027) | 3,8% |
| Fra 12 mesi (settembre 2027) | consensus 2,27%, con la correzione 2,60% |
| PIL a un anno (2° trim. 2027) | 1,16% a/a, contro un potenziale di 1,26% |
| Disoccupazione (agosto 2027) | 6,32%, contro il 6,5% noto all'indagine |
| PIL del 4° trimestre 2026 | +0,29% t/t, quasi esattamente il potenziale (0,31%) |

## 7. Area euro e Stati Uniti: cosa cambia e perché

| Aspetto | USA (Shapiro) | Area euro (questo progetto) | Perché |
|---|---|---|---|
| Normalità della heatmap | media 2016–2019 | 2002–2019, inflazione centrata sul 2% | il 2016–2019 europeo aveva inflazione all'1% e tassi negativi |
| Consensus per il trimestre in corso | SPF Philadelphia, crescita t/t del trimestre | non esiste | la SPF BCE dà solo orizzonti annuali e mobili |
| Dove si usa "consensus + Ridge" | PIL corrente e a un anno, payroll | inflazione, PIL e disoccupazione a un anno | si segue l'orizzonte che il consensus offre |
| PIL corrente | consensus + Ridge, poi GDPNow | bridge regression Ridge | manca un consensus trimestrale e un nowcast ufficiale gratuito |
| Dati real-time | archivio Philadelphia dagli anni '60 | vintage Eurostat del PIL solo dal 2014 | si stima su dati rivisti e si verifica sulle prime stime |
| Tipo di modello | XGBoost per inflazione, attività, lavoro | Ridge | storia più corta (HICP dal 1997, SPF dal 1999); alla prova gli alberi non battono il modello ingenuo |
| Inflazione di riferimento | PCE | HICP | è la misura dell'obiettivo di ciascuna banca centrale; la flash HICP esce a fine mese |
| Riferimento per il PIL | potenziale del CBO | attese SPF di lungo periodo | non esiste una stima ufficiale gratuita, trimestrale e lunga del potenziale europeo |
| Mercato del lavoro | payroll, richieste di sussidio, JOLTS | disoccupazione mensile, posti vacanti trimestrali | l'Europa non ha payroll mensili armonizzati |
| Geografia | un paese | unione monetaria: heatmap per 5 aree, barometri per l'area euro | politica monetaria comune, economie diverse |

## 8. L'archivio real-time

Ogni esecuzione di `build.py` salva due cose in `archive/`:

- **Vintage dei dati:** gli ultimi 36 mesi (o 12 trimestri) di ogni serie, per ogni area, in `archive/vintages/AAAA-MM-GG.json.gz`. Il file si scrive solo se qualche numero è cambiato dal precedente. Pesa circa 30 KB, quindi pochi MB all'anno.
- **Previsioni:** una riga per barometro e giorno in `archive/forecasts.csv`, con previsione, consensus e riferimento.

Il workflow le salva su GitHub insieme ai JSON. Col tempo diventano un archivio "come era noto quel giorno", lo stesso tipo di dati del Real-Time Data Set della Philadelphia Fed che Shapiro usa per il PIL. Permettono due cose oggi impossibili per l'area euro: addestrare i modelli sulle prime stime invece che sui dati rivisti, e valutare le previsioni davvero fatte in passato.

Per rileggerlo:

```python
from archive import load_vintages
v = load_vintages("hicp_total", "EA")   # una colonna per giorno di aggiornamento
prima_stima = v.bfill(axis=1).iloc[:, 0]
```

## 9. Limiti da tenere a mente

- **Dati rivisti.** Le prove usano i dati di oggi con ritardi approssimati, non quelli realmente disponibili allora (stesso limite dichiarato da Shapiro per quasi tutti i suoi barometri). Il confronto con le prime stime del PIL dà comunque un errore simile.
- **Campioni piccoli.** I modelli con consensus hanno circa 100 indagini trimestrali: per questo impostazioni fisse e pochi indicatori.
- **2021–2023.** Lo shock energetico domina gli errori: per questo le tabelle mostrano anche i periodi senza 2020–2023.
- **Disoccupazione strutturalmente più bassa.** Può far sembrare il mercato del lavoro più teso di quanto sia.
- **Barometri solo per l'area euro.** Le heatmap ci sono per i quattro paesi, i modelli no.

## 10. Prossimi passi possibili

1. **PIL dell'area euro senza Irlanda**, sommando i paesi, per un nowcast meno rumoroso.
2. **Nowcast per Germania, Francia, Italia e Spagna** con la stessa bridge regression.
3. **Ampiezza dell'inflazione** sulle 555 voci HICP disponibili, come la "breadth" e l'ISMI di Shapiro.
4. **Aspettative delle famiglie della BCE** (Consumer Expectations Survey, dal 2020) appena la storia sarà abbastanza lunga.
5. **Altre economie:** Regno Unito, Giappone, Canada e Cina partendo dal catalogo di fonti verificate.

## 11. Glossario minimo

- **z-score:** (valore − media di riferimento) / deviazione standard. +2 vuol dire "molto sopra il normale".
- **Ridge:** regressione lineare con una penalità che restringe i coefficienti verso zero. Con molti indicatori correlati e pochi dati evita di inseguire il rumore.
- **RMSE:** radice dell'errore quadratico medio, nella stessa unità della variabile (punti percentuali). Più basso è meglio.
- **Fuori campione:** ogni previsione è fatta con un modello stimato solo sui dati precedenti.
- **Bridge regression:** collega indicatori mensili (indagini, produzione) a un dato trimestrale (il PIL) prima che quest'ultimo esca.
