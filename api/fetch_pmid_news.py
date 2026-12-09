#!/usr/bin/env python3
# VERSIONE: v1.8 - IPv4 forzato + PubMed Ufficiale con NCBI API Key
import json
import os
import socket
import urllib.parse
import urllib.request

VERSION = "v1.8"
BASE_URL = "https://nih.gov"
NCBI_API_KEY = "dd823a09c63259d026653fb9475b0d469607"

# Forza tutta la libreria di rete Python a usare solo IPv4 (risolve i blocchi IPv6 di Aruba)
_orig_getaddrinfo = socket.getaddrinfo
def _ipv4_only_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
    return _orig_getaddrinfo(host, port, socket.AF_INET, type, proto, flags)
socket.getaddrinfo = _ipv4_only_getaddrinfo


def chiama_api_pubmed(endpoint: str, parametri: dict) -> dict:
    parametri_completi = {
        **parametri,
        "api_key": NCBI_API_KEY,
        "tool": "inatural_joomla_widget",
        "email": "info@inatural.it",
    }
    query = urllib.parse.urlencode(parametri_completi)
    url = f"{BASE_URL}/{endpoint}?{query}"

    richiesta = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; iNaturalJoomlaWidget/1.8; +https://inatural.it)",
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(richiesta, timeout=15) as risposta:
        raw_body = risposta.read().decode("utf-8-sig", errors="replace").strip()
        return json.loads(raw_body)


def cerca_articoli(parola_chiave: str, numero_articoli: int = 5) -> list[dict]:
    risultato_ricerca = chiama_api_pubmed(
        "esearch.fcgi",
        {
            "db": "pubmed",
            "term": f"{parola_chiave}[Title/Abstract]",
            "retmax": numero_articoli,
            "sort": "pub_date",
            "retmode": "json",
        },
    )
    lista_pmid = risultato_ricerca.get("esearchresult", {}).get("idlist", [])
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
                "link": f"https://nih.gov{pmid}/",
            }
        )

    return elenco_pulito


def main():
    print("Content-Type: application/json; charset=utf-8\n")

    query_string = os.environ.get("QUERY_STRING", "")
    parametri = urllib.parse.parse_qs(query_string)

    keyword = parametri.get("key", [""])[0].strip()
    try:
        limit = int(parametri.get("limit", ["5"])[0])
    except ValueError:
        limit = 5

    if not keyword:
        print(json.dumps({"version": VERSION, "articoli": []}))
        return

    try:
        articoli = cerca_articoli(keyword, numero_articoli=limit)
        print(json.dumps(articoli, ensure_ascii=False))
    except Exception as exc:
        print(json.dumps({"version": VERSION, "errore": str(exc)}))


if __name__ == "__main__":
    main()
