"""
PubMed Literature Feed Microservice
Author: Eva Melodia
Copyright (c) 2026 Eva Melodia - Licensed under the MIT License
"""
# VERSIONE: v2.5 (Progressive Backfill N -> N-1 -> 1 fino al raggiungimento di limit)
from flask import Flask, jsonify, request
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

app = Flask(__name__)

VERSION = "v2.5"
BASE_URL = "https://" + "eutils.ncbi.nlm.nih.gov" + "/entrez/eutils"

NCBI_API_KEY = os.environ.get("NCBI_API_KEY", "")
NCBI_TOOL = os.environ.get("NCBI_TOOL", "pubmed_rest_microservice")
NCBI_EMAIL = os.environ.get("NCBI_EMAIL", "admin@example.com")


def chiama_api_pubmed(endpoint: str, parametri: dict) -> dict:
    parametri_completi = {
        **parametri,
        "tool": NCBI_TOOL,
        "email": NCBI_EMAIL,
    }
    if NCBI_API_KEY:
        parametri_completi["api_key"] = NCBI_API_KEY

    query = urllib.parse.urlencode(parametri_completi)
    url = f"{BASE_URL}/{endpoint}?{query}"
    richiesta = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; PubMedMicroservice/2.5)",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(richiesta, timeout=10) as risposta:
            return json.loads(risposta.read().decode("utf-8"))
    except urllib.error.HTTPError as he:
        safe_url = url.replace(NCBI_API_KEY, "***") if NCBI_API_KEY else url
        raise RuntimeError(f"NCBI HTTP {he.code} ({he.reason}) su {safe_url}")


def estrai_termini(raw_key: str) -> list[str]:
    parti = re.split(r"[,;]+", raw_key)
    termini = []
    for p in parti:
        pulito = p.strip()
        if pulito and pulito.lower() not in [t.lower() for t in termini]:
            termini.append(pulito)
    return termini


def esegui_esearch(term_query: str, numero_articoli: int) -> list[str]:
    risultato = chiama_api_pubmed(
        "esearch.fcgi",
        {
            "db": "pubmed",
            "term": term_query,
            "retmax": numero_articoli,
            "sort": "pub_date",
            "retmode": "json",
        },
    )
    return risultato.get("esearchresult", {}).get("idlist", [])


def cerca_articoli(parola_chiave: str, numero_articoli: int = 5) -> list[dict]:
    if any(token in parola_chiave for token in ("[", " AND ", " OR ", " NOT ")):
        lista_pmid = esegui_esearch(parola_chiave, numero_articoli)
    else:
        termini = estrai_termini(parola_chiave)
        lista_pmid = []

        # Riempimento progressivo: scala da N a 1 finché non raggiunge numero_articoli
        for k in range(len(termini), 0, -1):
            if len(lista_pmid) >= numero_articoli:
                break

            sottoinsieme = termini[:k]
            if k > 1:
                query = " AND ".join(f'"{t}"[Title/Abstract]' for t in sottoinsieme)
            else:
                query = f'"{sottoinsieme[0]}"[Title]'

            # Chiede qualche risultato in più per compensare eventuali PMID già raccolti ai livelli superiori
            candidati = esegui_esearch(query, numero_articoli + len(lista_pmid))
            for pmid in candidati:
                if pmid not in lista_pmid:
                    lista_pmid.append(pmid)
                    if len(lista_pmid) >= numero_articoli:
                        break

    if not lista_pmid:
        return []

    risultato_dettagli = chiama_api_pubmed(
        "esummary.fcgi",
        {
            "db": "pubmed",
            "id": ",".join(lista_pmid),
            "retmode": "json",
        },
    )
    blocco_articoli = risultato_dettagli.get("result", {})

    elenco_pulito = []
    for pmid in lista_pmid:
        dati = blocco_articoli.get(pmid)
        if not dati:
            continue

        autori_grezzi = dati.get("authors", [])
        nomi_autori = [a.get("name", "") for a in autori_grezzi[:3] if a.get("name")]
        stringa_autori = ", ".join(nomi_autori) + (" et al." if len(autori_grezzi) > 3 else "")

        elenco_pulito.append(
            {
                "pmid": str(pmid),
                "titolo": dati.get("title", "").rstrip("."),
                "autori": stringa_autori,
                "rivista": dati.get("source", ""),
                "data": dati.get("pubdate", ""),
                "link": "https://" + f"pubmed.ncbi.nlm.nih.gov/{pmid}/",
            }
        )

    return elenco_pulito


@app.route("/api/fetch_pmid_news", methods=["GET"])
def fetch_pmid_news():
    keyword = request.args.get("key", "").strip()
    limit = request.args.get("limit", default=5, type=int)

    if not keyword:
        risposta = jsonify({"version": VERSION, "errore": "Parametro 'key' mancante"})
        risposta.headers["Access-Control-Allow-Origin"] = "*"
        return risposta, 400

    try:
        articoli = cerca_articoli(keyword, numero_articoli=limit)
        risposta = jsonify(articoli)
        risposta.headers["Access-Control-Allow-Origin"] = "*"
        return risposta
    except Exception as exc:
        risposta = jsonify({"version": VERSION, "errore": str(exc)})
        risposta.headers["Access-Control-Allow-Origin"] = "*"
        return risposta, 500
