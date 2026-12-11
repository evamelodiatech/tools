"""
Modulo: lib/rss_feed_parser.py
Versione: 1.0.0
Descrizione: Client HTTP e parser XML standard per feed RSS 2.0 con normalizzazione
             verso lo schema relazionale MySQL di INatural.it.
"""

import urllib.error
import urllib.request
import xml.etree.ElementTree as ElementTree
from datetime import datetime
from typing import Any

from lib.text_utils import (
    generate_deterministic_id,
    get_clean_url,
    parse_rss_date_to_utc_iso,
    strip_html_and_truncate,
)

__version__ = "1.0.0"

DEFAULT_USER_AGENT = "Mozilla/5.0 (compatible; INaturalHealthETL/1.0; +https://inatural.it)"


def iso_utc_to_mysql_datetime(iso_utc_string: str) -> tuple[float, str]:
    """Converte una stringa ISO 8601 UTC in (timestamp_unix, 'YYYY-MM-DD HH:MM:SS')."""
    parsed_datetime = datetime.fromisoformat(iso_utc_string)
    return parsed_datetime.timestamp(), parsed_datetime.strftime("%Y-%m-%d %H:%M:%S")


def fetch_and_parse_rss_feed(
    source_name: str,
    feed_url: str,
    timeout_seconds: int = 6,
    summary_max_length: int = 220,
) -> tuple[list[dict[str, Any]], str | None]:
    """
    Scarica e analizza un singolo feed RSS 2.0.
    Restituisce la tupla (articoli_normalizzati, messaggio_errore_o_None).
    """
    http_request = urllib.request.Request(
        feed_url,
        headers={
            "User-Agent": DEFAULT_USER_AGENT,
            "Accept": "application/rss+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
        },
    )

    try:
        with urllib.request.urlopen(http_request, timeout=timeout_seconds) as http_response:
            raw_xml_bytes = http_response.read()
    except (urllib.error.URLError, TimeoutError, OSError) as network_error:
        return [], f"{source_name}: {str(network_error)}"

    try:
        xml_root = ElementTree.fromstring(raw_xml_bytes)
    except ElementTree.ParseError as xml_error:
        return [], f"{source_name}: XML ParseError ({str(xml_error)})"

    normalized_articles: list[dict[str, Any]] = []

    for item_element in xml_root.findall(".//item"):
        cleaned_title = strip_html_and_truncate(
            item_element.findtext("title") or "",
            max_length=250,
        )
        cleaned_summary = strip_html_and_truncate(
            item_element.findtext("description") or "",
            max_length=summary_max_length,
        )
        cleaned_url = get_clean_url(item_element.findtext("link") or "")

        if not cleaned_title or not cleaned_url:
            continue

        iso_published_date = parse_rss_date_to_utc_iso(item_element.findtext("pubDate"))
        unix_timestamp, mysql_datetime = iso_utc_to_mysql_datetime(iso_published_date)
        article_sha256_hash = generate_deterministic_id(cleaned_url, length=64)

        normalized_articles.append(
            {
                "article_hash": article_sha256_hash,
                "source": source_name[:100],
                "title": cleaned_title,
                "summary": cleaned_summary if cleaned_summary else None,
                "url": cleaned_url[:512],
                "published_at": mysql_datetime,
                "_sort_timestamp": unix_timestamp,
            }
        )

    return normalized_articles, None
