"""
Modulo: lib/cache.py
Versione: 1.0.0
Descrizione: Cache JSON su filesystem con scrittura atomica e fallback su dati scaduti.
"""

import json
import os
import tempfile
import time
from pathlib import Path
from typing import Any

__version__ = "1.0.0"


class AtomicJsonCache:
    """Gestisce una cache JSON su filesystem con scrittura atomica e fallback su dati scaduti."""

    def __init__(
        self,
        cache_directory: str = "/tmp",
        cache_name: str = "default",
        ttl_seconds: int = 900,
    ) -> None:
        self.base_dir = Path(cache_directory)
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.cache_file = self.base_dir / f"{cache_name}.json"
        self.ttl_seconds = ttl_seconds

    def is_expired(self) -> bool:
        if not self.cache_file.exists():
            return True
        file_age_seconds = time.time() - self.cache_file.stat().st_mtime
        return file_age_seconds > self.ttl_seconds

    def read_valid_data(self) -> Any | None:
        """Legge i dati dalla cache solo se esistono e non hanno superato il TTL."""
        if self.is_expired():
            return None
        return self._load_json_from_disk()

    def read_stale_fallback(self) -> Any | None:
        """Legge i dati dalla cache anche se scaduti (usato in caso di errore delle fonti esterne)."""
        if not self.cache_file.exists():
            return None
        return self._load_json_from_disk()

    def write_atomically(self, payload: Any) -> None:
        """Scrive il JSON su un file temporaneo e lo sostituisce atomicamente."""
        file_descriptor, temp_file_path = tempfile.mkstemp(dir=self.base_dir, suffix=".tmp")
        try:
            with os.fdopen(file_descriptor, "w", encoding="utf-8") as temp_file:
                json.dump(payload, temp_file, ensure_ascii=False)
            os.replace(temp_file_path, self.cache_file)
        except Exception:
            if os.path.exists(temp_file_path):
                os.remove(temp_file_path)
            raise

    def invalidate(self) -> None:
        """Elimina il file di cache se presente."""
        if self.cache_file.exists():
            self.cache_file.unlink()

    def _load_json_from_disk(self) -> Any | None:
        try:
            with self.cache_file.open("r", encoding="utf-8") as f:
                return json.load(f)
        except (OSError, json.JSONDecodeError):
            return None
