# xpt2csv — Open Biomedical Data Converter

Utility CLI per convertire dataset epidemiologici e clinici distribuiti in formati proprietari **SAS Transport (`.xpt`)** o file a larghezza fissa **CDC Linked Mortality (`.dat`)** in **CSV standard (`UTF-8`)**, pronti per Power BI, Python, R o fogli di calcolo.

Sviluppato nell'ambito del progetto di ricerca indipendente **[INatural.it](https://inatural.it)** per rendere accessibili e verificabili i dati biomedici pubblici (es. CDC / NHANES).

## Requisiti

```bash
pip install -r ../../requirements.txt
```

## Utilizzo

### 1. Conversione da file locale
Crea automaticamente il file `<nome_file>.csv` nella directory corrente:
```bash
python xpt2csv.py percorso/del/file/GLU_J.xpt
```

### 2. Specificare percorso e nome di output
```bash
python xpt2csv.py percorso/del/file/GLU_J.xpt -o csv_pronti/glicemia.csv
```

### 3. Conversione diretta da URL remoto (es. CDC NHANES)
```bash
python xpt2csv.py "https://cdc.gov" -o GLU_J.csv
```

### 4. Separatore punto e virgola (per importazione diretta in Excel)
```bash
python xpt2csv.py GLU_J.xpt --sep ";"
```

## Licenza
Rilasciato sotto licenza MIT — vedi il file [LICENSE](../../LICENSE) nella root del repository.
