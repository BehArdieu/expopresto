"""Illustrations libres récupérées sur Wikimedia Commons."""

import html
import json
import logging
import re
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

from core.schemas import Expose

logger = logging.getLogger(__name__)

MAX_ILLUSTRATIONS = 4
MAX_QUERIES = 6
MAX_IMAGE_BYTES = 8_000_000
_STOPWORDS = frozenset(
    """
    a ai au aux avec car ce ces cet cette chez comme dans de des du elle en es
    est et eu eux il ils je la le les leur leurs lui ma mais me mes moi mon ne
    nos notre nous on ont ou par pas plus pour qu que qui sa se ses son sont
    sur ta te tes ton tu un une vos votre vous y à donc déjà entre être faire
    fait moins où sans sous tout tous toute toutes très vers
    """.split()
)
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
ALLOWED_HOSTS = frozenset({"commons.wikimedia.org", "upload.wikimedia.org"})
USER_AGENT = "ExpoPresto/1.0 (générateur d'exposés scolaires; local)"
ALLOWED_MIME = frozenset({"image/jpeg", "image/png"})


@dataclass(frozen=True)
class Illustration:
    """Image et mention de source à imprimer à côté."""

    content: bytes
    credit: str


def illustration_parts(image: Illustration | bytes) -> tuple[bytes, str]:
    """Sépare le fichier et la mention, y compris pour une image déjà en octets."""
    if isinstance(image, Illustration):
        return image.content, image.credit
    return image, ""


def fetch_illustrations(expose: Expose) -> tuple[list[Illustration | None], list[str]]:
    """Cherche au plus quatre images libres, une par partie."""
    images: list[Illustration | None] = []
    warnings: list[str] = []
    used: set[str] = set()
    for section in expose.sections[:MAX_ILLUSTRATIONS]:
        title = section.title.strip() or expose.title
        try:
            found = _search_section(section, expose, used)
        except (HTTPError, URLError, TimeoutError, OSError, ValueError):
            logger.warning("Illustration indisponible pour une partie.")
            images.append(None)
            warnings.append(
                f"L'image de « {title} » n'a pas pu être récupérée. Le texte est conservé."
            )
            continue
        if found is None:
            images.append(None)
            warnings.append(
                f"Aucune image libre trouvée pour « {title} » sur Wikimedia Commons."
            )
            continue
        used.add(found.credit)
        images.append(found)
    return images, warnings


def _search_section(section, expose: Expose, used: set[str]) -> Illustration | None:
    """Essaie les mots concrets, puis le titre de la partie, puis le thème."""
    for query in _search_terms(section, expose):
        found = _search_commons(query, used)
        if found is not None:
            return found
    return None


def _search_terms(section, expose: Expose) -> list[str]:
    ordered: list[str] = []
    chunks = [
        *section.bullets,
        *(section.paragraphs[:1]),
        section.title,
        expose.title,
    ]
    for chunk in chunks:
        for term in _terms(chunk):
            if term not in ordered:
                ordered.append(term)
            if len(ordered) >= MAX_QUERIES:
                return ordered
    return ordered


def _terms(text: str) -> list[str]:
    words = re.findall(r"[A-Za-zÀ-ÖØ-öø-ÿ][A-Za-zÀ-ÖØ-öø-ÿ'-]*", text)
    found: list[str] = []
    for word in words:
        token = word.lower().strip("'-")
        if "'" in token:
            token = token.split("'")[-1]
        if len(token) < 3 or token in _STOPWORDS or token in found:
            continue
        found.append(token)
    found.sort(key=len, reverse=True)
    return found


def _search_commons(query: str, used: set[str]) -> Illustration | None:
    payload = json.loads(_http_get(_search_url(query)).decode("utf-8"))
    pages = payload.get("query", {}).get("pages", {})
    if not isinstance(pages, dict):
        return None
    ordered = sorted(pages.values(), key=lambda page: page.get("index", 10_000))
    for page in ordered:
        title = str(page.get("title", "")) if isinstance(page, dict) else ""
        if title and title in used:
            continue
        image = _candidate(page)
        if image is not None:
            if title:
                used.add(title)
            return image
    return None


def _search_url(query: str) -> str:
    cleaned = " ".join(re.sub(r"[^\w\s'-]", " ", query, flags=re.UNICODE).split())
    params = {
        "action": "query",
        "format": "json",
        "generator": "search",
        "gsrsearch": f"filetype:bitmap {cleaned[:120]}",
        "gsrnamespace": "6",
        "gsrlimit": "12",
        "prop": "imageinfo",
        "iiprop": "url|mime|extmetadata",
        "iiurlwidth": "1024",
        "uselang": "fr",
    }
    return f"{COMMONS_API}?{urlencode(params)}"


def _candidate(page: object) -> Illustration | None:
    if not isinstance(page, dict):
        return None
    info = page.get("imageinfo")
    if not isinstance(info, list) or not info or not isinstance(info[0], dict):
        return None
    details = info[0]
    if details.get("mime") not in ALLOWED_MIME:
        return None
    metadata = details.get("extmetadata")
    if not isinstance(metadata, dict):
        return None
    license_name = _metadata_value(metadata, "LicenseShortName")
    if not _license_ok(license_name):
        return None
    address = details.get("thumburl") or details.get("url")
    if not isinstance(address, str):
        return None
    try:
        content = _http_get(address)
    except (HTTPError, URLError, TimeoutError, OSError, ValueError):
        return None
    if not _is_bitmap(content):
        return None
    credit = _credit(str(page.get("title", "")), license_name, _metadata_value(metadata, "Artist"))
    return Illustration(content=content, credit=credit)


def _license_ok(name: str) -> bool:
    lowered = name.lower()
    if any(marker in lowered for marker in ("nc", "noncommercial", "nd", "noderiv", "copyright", "fair use")):
        return False
    return any(
        marker in lowered
        for marker in (
            "public domain",
            "domaine public",
            "cc0",
            "cc by",
            "cc-by",
            "gfdl",
            "attribution",
            "sharealike",
            "share alike",
        )
    )


def _metadata_value(metadata: dict, key: str) -> str:
    raw = metadata.get(key, {})
    value = raw.get("value", "") if isinstance(raw, dict) else ""
    text = re.sub(r"<[^>]+>", " ", html.unescape(str(value)))
    return " ".join(text.split())


def _credit(title: str, license_name: str, author: str) -> str:
    name = title.removeprefix("File:").removeprefix("Fichier:")
    name = re.sub(r"\.[A-Za-z0-9]{2,5}$", "", name).replace("_", " ")
    name = " ".join(name.split())[:80] or "Image"
    parts = ["Wikimedia Commons", name, license_name]
    if author:
        parts.append(author[:80])
    return " — ".join(parts)[:220]


def _is_bitmap(content: bytes) -> bool:
    return content.startswith(b"\x89PNG\r\n\x1a\n") or content.startswith(b"\xff\xd8\xff")


def _http_get(url: str) -> bytes:
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS:
        raise ValueError("adresse refusée")
    request = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(request, timeout=20) as response:
        payload = response.read(MAX_IMAGE_BYTES + 1)
    if len(payload) > MAX_IMAGE_BYTES:
        raise ValueError("image trop lourde")
    return payload
