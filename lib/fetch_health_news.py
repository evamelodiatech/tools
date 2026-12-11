"""
Modulo: api/fetch_health_news.py
Versione: 1.0.0
Descrizione: Endpoint Flask stateless per estrazione RSS, deduplicazione e classificazione
             tematica DB-driven per INatural.it.
"""

import os
import re
import sys
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

from flask import Flask, Response, jsonify, request

ROOT_DIRECTORY = Path(__file__).resolve().parent.parent
if str(ROOT_DIRECTORY) not in sys.path:
    sys.path.insert(0, str(ROOT_DIRECTORY))

from lib.cache import AtomicJsonCache
from lib.rss_feed_parser import fetch_and_parse_rss_feed
from lib.text_utils import (
    compile_tag_search_patterns,
    find_matching_tags,
    generate_deterministic_id,
)

__version__ = "1.0.0"
API_VERSION = "1.0.0"
CACHE_TTL_SECONDS = int(os.environ.get("HEALTH_CACHE_TTL", "900"))
TITLE_SIMILARITY_THRESHOLD = 0.85

app = Flask(__name__)


def is_request_authorized(incoming_request: Any) -> bool:
    """Verifica il token API se configurato nella variabile d'ambiente ETL_API_TOKEN."""
    expected_token = os.environ.get("ETL_API_TOKEN", "").strip()
    if not expected_token:
        return True
    provided_token = (
        incoming_request.headers.get("X-API-Token", "").strip()
        or incoming_request.args.get("token", "").strip()
    )
    return provided_token == expected_token


def apply_cors_headers(http_response: Response) -> Response:
    """Aggiunge gli header CORS standard alla risposta HTTP."""
    http_response.headers["Access-Control-Allow-Origin"] = "*"
    http_response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    http_response.headers["Access-Control-Allow-Headers"] = "Content-Type, X-API-Token"
    return http_response


def normalize_title_for_deduplication(raw_title: str) -> str:
    """Normalizza il titolo per individuare lanci d'agenzia identici o quasi identici."""
    lowercase_title = raw_title.lower()
    alphanumeric_only = re.sub(r"[^a-z0-9àèéìòù\s]", "", lowercase_title)
    return re.sub(r"\s+", " ", alphanumeric_only).strip()


def is_duplicate_article_title(
    normalized_candidate: str,
    seen_normalized_titles: list[str],
    similarity_threshold: float = TITLE_SIMILARITY_THRESHOLD,
) -> bool:
    """Restituisce True se il titolo normalizzato è già presente o supera la soglia di similitudine."""
    if not normalized_candidate:
        return True
    for existing_title in seen_normalized_titles:
        if normalized_candidate == existing_title:
            return True
        similarity_ratio = SequenceMatcher(None, normalized_candidate, existing_title).ratio()
        if similarity_ratio >= similarity_threshold:
            return True
    return False


def sort_keywords_by_specificity(raw_keywords: list[str]) -> list[str]:
    """Ordina le search-key per lunghezza decrescente affinché i termini composti abbiano priorità."""
    unique_keywords = {keyword.strip() for keyword in raw_keywords if keyword and keyword.strip()}
    return sorted(unique_keywords, key=len, reverse=True)


def classify_article_topic(
    article_title: str,
    article_summary: str | None,
    compiled_include_patterns: dict[str, re.Pattern],
    compiled_exclude_patterns: dict[str, re.Pattern],
) -> tuple[str, str | None]:
    """
    Classifica l'articolo in ('natural', matched_keyword) oppure ('generale', None)
    sfruttando i pattern pre-compilati da lib/text_utils.py.
    """
    searchable_text = f"{article_title} {article_summary or ''}"

    excluded_matches = find_matching_tags(searchable_text, compiled_exclude_patterns)
    if excluded_matches:
        return "generale", None

    included_matches = find_matching_tags(searchable_text, compiled_include_patterns)
    if included_matches:
        return "natural", included_matches[0]

    return "generale", None


@app.route("/api/fetch_health_news", methods=["GET", "POST", "OPTIONS"])
def fetch_health_news() -> Response:
    if request.method == "OPTIONS":
        return apply_cors_headers(Response("", status=204))

    if not is_request_authorized(request):
        unauthorized_response = jsonify({"status": "unauthorized", "version": API_VERSION})
        unauthorized_response.status_code = 401
        return apply_cors_headers(unauthorized_response)

    request_payload: dict[str, Any] = request.get_json(silent=True) or {}

    configured_feeds = request_payload.get("feeds") or []
    if not configured_feeds:
        bad_request_response = jsonify(
            {
                "status": "bad_request",
                "version": API_VERSION,
                "error": "Parametro 'feeds' mancante o vuoto nel payload JSON.",
            }
        )
        bad_request_response.status_code = 400
        return apply_cors_headers(bad_request_response)

    raw_include_keywords = request_payload.get("include_keywords") or []
    raw_exclude_keywords = request_payload.get("exclude_keywords") or []

    ordered_include_keywords = sort_keywords_by_specificity(raw_include_keywords)
    ordered_exclude_keywords = sort_keywords_by_specificity(raw_exclude_keywords)

    compiled_include_patterns = compile_tag_search_patterns(ordered_include_keywords)
    compiled_exclude_patterns = compile_tag_search_patterns(ordered_exclude_keywords)

    try:
        max_articles_limit = max(1, min(int(request_payload.get("limit", 100)), 200))
    except (TypeError, ValueError):
        max_articles_limit = 100

    bypass_cache = bool(request_payload.get("nocache", False)) or (
        request.args.get("nocache") == "1"
    )

    cache_fingerprint = generate_deterministic_id(
        f"{configured_feeds}|{ordered_include_keywords}|{ordered_exclude_keywords}|{max_articles_limit}",
        length=16,
    )
    json_cache = AtomicJsonCache(
        cache_directory="/tmp",
        cache_name=f"health_etl_{cache_fingerprint}",
        ttl_seconds=CACHE_TTL_SECONDS,
    )

    if not bypass_cache:
        cached_response_payload = json_cache.read_valid_data()
        if isinstance(cached_response_payload, dict):
            cached_response_payload["cache_hit"] = True
            return apply_cors_headers(jsonify(cached_response_payload))

    aggregated_raw_articles: list[dict[str, Any]] = []
    feed_execution_statuses: list[dict[str, Any]] = []

    for feed_entry in configured_feeds:
        if not isinstance(feed_entry, dict):
            continue
        source_name = str(feed_entry.get("source_name", "")).strip()
        feed_url = str(feed_entry.get("feed_url", "")).strip()
        if not source_name or not feed_url:
            continue

        fetched_items, fetch_error = fetch_and_parse_rss_feed(source_name, feed_url)
        feed_execution_statuses.append(
            {
                "source_name": source_name,
                "feed_url": feed_url,
                "items_fetched": len(fetched_items),
                "error": fetch_error,
            }
        )
        aggregated_raw_articles.extend(fetched_items)

    if not aggregated_raw_articles:
        stale_response_payload = json_cache.read_stale_fallback()
        if isinstance(stale_response_payload, dict):
            stale_response_payload["cache_hit"] = True
            stale_response_payload["stale_fallback"] = True
            stale_response_payload["feed_status"] = feed_execution_statuses
            return apply_cors_headers(jsonify(stale_response_payload))

    aggregated_raw_articles.sort(key=lambda item: item["_sort_timestamp"], reverse=True)

    deduplicated_articles: list[dict[str, Any]] = []
    seen_article_hashes: set[str] = set()
    seen_normalized_titles: list[str] = []
    natural_articles_count = 0

    for raw_article in aggregated_raw_articles:
        if raw_article["article_hash"] in seen_article_hashes:
            continue

        normalized_title = normalize_title_for_deduplication(raw_article["title"])
        if is_duplicate_article_title(normalized_title, seen_normalized_titles):
            continue

        classified_type, matched_keyword = classify_article_topic(
            raw_article["title"],
            raw_article["summary"],
            compiled_include_patterns,
            compiled_exclude_patterns,
        )
        if classified_type == "natural":
            natural_articles_count += 1

        seen_article_hashes.add(raw_article["article_hash"])
        seen_normalized_titles.append(normalized_title)

        deduplicated_articles.append(
            {
                "article_hash": raw_article["article_hash"],
                "source": raw_article["source"],
                "title": raw_article["title"],
                "summary": raw_article["summary"],
                "url": raw_article["url"],
                "published_at": raw_article["published_at"],
                "news_type": classified_type,
                "matched_keyword": matched_keyword,
            }
        )

        if len(deduplicated_articles) >= max_articles_limit:
            break

    response_payload = {
        "status": "ok" if deduplicated_articles else "degraded",
        "version": API_VERSION,
        "cache_hit": False,
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
        "count_total": len(deduplicated_articles),
        "count_natural": natural_articles_count,
        "count_generale": len(deduplicated_articles) - natural_articles_count,
        "feed_status": feed_execution_statuses,
        "articles": deduplicated_articles,
    }

    if deduplicated_articles:
        json_cache.write_atomically(response_payload)

    return apply_cors_headers(jsonify(response_payload))
