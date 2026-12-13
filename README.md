# Barometro economico dell'area euro

Heatmap e barometri per area euro, Germania, Francia, Italia e Spagna, sul modello della
[Economic Data Dashboard](https://adamshap.github.io/data-dashboard/) di Adam Hale Shapiro.

```
pip install -r requirements.txt
python pipeline/build.py
cd site && python -m http.server 8000
```

Tutta la spiegazione (dati, metodi, differenze con la versione USA, risultati, limiti) è in
[docs/SPIEGAZIONE.md](docs/SPIEGAZIONE.md).
