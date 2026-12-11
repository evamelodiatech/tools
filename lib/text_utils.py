"""
Modulo: lib/text_utils.py
Versione: 1.2.0
Descrizione: Funzioni pure per sanitizzazione HTML, pulizia URL,
             parsing date e matching deterministico su search-key dedicate.
"""

import hashlib
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse, urlunparse
from bs4 import BeautifulSoup

__version__ = "1.2.0"

def strip_html_and_truncate(raw_html: str, max_length: int = 320) -> str:
    """Rimuove i tag HTML, normalizza gli spazi e tronca senza spezzare le parole."""
    if not raw_html:
        return ""
    soup = BeautifulSoup(raw_html, "html.parser")
    clean_text = re.sub(r"\s+", " ", soup.get_text(" ", strip=True)).strip()
    if max_length and len(clean_text) > max_length:
        clean_text = clean_text[: max_length - 1].rsplit(" ", 1)[0] + "…"
    return clean_text

def get_clean_url(raw_url: str) -> str:
    """Rimuove query string e frammenti (es. utm_source) per confrontare gli URL."""
    parsed = urlparse(raw_url.strip())
    return urlunparse((parsed.scheme, parsed.netloc, parsed.path, "", "", ""))

def generate_deterministic_id(source_text: str, length: int = 16) -> str:
    """Genera una chiave univoca ripetibile a partire da una stringa (es. URL pulito)."""
    return hashlib.sha256(source_text.encode("utf-8")).hexdigest()[:length]

def parse_rss_date_to_utc_iso(raw_date: str | None) -> str:
    """Converte una data RSS (RFC 2822) in stringa ISO 8601 UTC."""
    if raw_date:
        try:
            dt = parsedate_to_datetime(raw_date)
            dt_utc = dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
            return dt_utc.isoformat()
        except (ValueError, TypeError):
            pass
    return datetime.now(timezone.utc).isoformat()

def _build_search_regex(search_term: str) -> re.Pattern:
    """
    Compila una regex con word boundaries (\b).
    Per parole singole italiane >= 6 lettere che finiscono per vocale (non acronimi),
    tollera la variazione della desinenza finale (singolare/plurale/genere).
    """
    clean_term = search_term.strip()
    is_acronym = clean_term.isupper()

    if not is_acronym and " " not in clean_term and len(clean_term) >= 6 and clean_term[-1].lower() in "aeiou":
        stem = re.escape(clean_term[:-1])
        return re.compile(rf"\b{stem}[a-zàèéìòù]{{1,4}}\b", re.IGNORECASE)

    return re.compile(rf"\b{re.escape(clean_term)}\b", re.IGNORECASE)

def compile_tag_search_patterns(
    search_keys: list[str], ignored_tags: set[str] | None = None
) -> dict[str, re.Pattern]:
    """Compila la mappa {search_key: regex} escludendo eventuali chiavi nella blacklist."""
    ignored_lower = {item.strip().lower() for item in (ignored_tags or set())}
    compiled_map: dict[str, re.Pattern] = {}

    for raw_key in search_keys:
        clean_key = raw_key.strip()
        if len(clean_key) < 3 or clean_key.lower() in ignored_lower:
            continue
        compiled_map[clean_key] = _build_search_regex(clean_key)

    return compiled_map

def find_matching_tags(
    text_to_scan: str, compiled_patterns: dict[str, re.Pattern]
) -> list[str]:
    """Restituisce l'elenco delle search-key che trovano riscontro nel testo."""
    return [
        search_key
        for search_key, pattern in compiled_patterns.items()
        if pattern.search(text_to_scan)
    ]
