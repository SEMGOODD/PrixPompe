"""Téléchargement du flux instantané des prix des carburants"""

import io
import logging
import time
import zipfile

import httpx

logger = logging.getLogger(__name__)


def fetch_feed(url: str, timeout: float, retries: int = 3) -> bytes:
    """Télécharge le zip du flux et renvoie le contenu XML brut (bytes)."""
    for attempt in range(1, retries + 1):
        try:
            response = httpx.get(url, timeout=timeout, follow_redirects=True)
            response.raise_for_status()
            return _extract_xml(response.content)
        except (httpx.HTTPError, zipfile.BadZipFile) as exc:
            if attempt == retries:
                raise
            wait = 2**attempt  # 2 s, 4 s, 8 s...
            logger.warning(
                "Échec du téléchargement (tentative %d/%d) : %s. Nouvel essai dans %d s",
                attempt,
                retries,
                exc,
                wait,
            )
            time.sleep(wait)
    raise RuntimeError("unreachable")


def _extract_xml(zip_bytes: bytes) -> bytes:
    """Le flux est un zip contenant un seul fichier XML : on le lit en mémoire."""
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as archive:
        xml_names = [name for name in archive.namelist() if name.endswith(".xml")]
        if len(xml_names) != 1:
            raise zipfile.BadZipFile(f"1 fichier XML attendu, trouvé : {archive.namelist()}")
        return archive.read(xml_names[0])
