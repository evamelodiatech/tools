#!/usr/bin/env python3
"""
xpt2csv - Convertitore aperto per dataset biomedici SAS Transport (.xpt)
e CDC Linked Mortality Files (.dat) in formato CSV standard.

Autore: Eva Melodia (INatural.it)
Licenza: MIT
"""

import argparse
import io
import sys
from pathlib import Path
import pandas as pd
import requests


def carica_sorgente(sorgente: str):
    if sorgente.startswith(("http://", "https://")):
        headers = {"User-Agent": "Mozilla/5.0 (compatible; INatural-xpt2csv/1.0; +https://inatural.it)"}
        resp = requests.get(sorgente, headers=headers, timeout=30)
        resp.raise_for_status()
        nome_file = Path(sorgente.split("?")[0]).name
        return io.BytesIO(resp.content), nome_file

    path = Path(sorgente)
    if not path.exists():
        raise FileNotFoundError(f"File locale non trovato: {path}")
    return path, path.name


def converti(sorgente: str, output_file: str | None = None, sep: str = ",") -> Path:
    dati, nome_originale = carica_sorgente(sorgente)
    estensione = Path(nome_originale).suffix.lower()

    if estensione == ".xpt":
        df = pd.read_sas(dati, format="xport")
    elif estensione == ".dat":
        # Layout standard CDC Public-Use Linked Mortality Files
        colspecs = [(0, 6), (14, 15), (15, 16), (16, 19), (46, 49)]
        colonne = ["SEQN", "ELIGSTAT", "MORTSTAT", "UCOD_LEADING", "PERMTH_EXM"]
        df = pd.read_fwf(dati, colspecs=colspecs, names=colonne, dtype=str)
    else:
        raise ValueError(f"Formato '{estensione}' non supportato. Formati ammessi: .xpt, .dat")

    if "SEQN" in df.columns:
        df["SEQN"] = pd.to_numeric(df["SEQN"], errors="coerce").astype("Int64")

    out_path = Path(output_file) if output_file else Path(f"{Path(nome_originale).stem}.csv")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    df.to_csv(out_path, sep=sep, index=False, encoding="utf-8")
    print(f"[OK] {nome_originale} -> {out_path} ({len(df)} righe, {len(df.columns)} colonne)")
    return out_path


def main():
    parser = argparse.ArgumentParser(
        prog="xpt2csv",
        description="Converte file SAS Transport (.xpt) o CDC Linked Mortality (.dat) in CSV aperto.",
    )
    parser.add_argument("input", help="Percorso locale o URL diretto del file (.xpt o .dat)")
    parser.add_argument("-o", "--output", help="Percorso/nome del file CSV di destinazione (opzionale)")
    parser.add_argument(
        "-s", "--sep", default=",", help="Separatore CSV (default: ',' — usa ';' per Excel italiano)"
    )
    args = parser.parse_args()

    try:
        converti(args.input, args.output, args.sep)
    except Exception as exc:
        print(f"[ERRORE] {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
