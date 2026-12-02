"""GET /api/doi?doi=10.xxxx/yyy — look up paper details on Crossref (public, no key needed)."""
import re
from urllib.parse import quote

import httpx
from fastapi import APIRouter

from ..config import get_settings
from ..errors import ApiError

router = APIRouter()
DOI = re.compile(r"^10\.\S{1,200}/\S{1,300}$")


def _strip(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s)).strip()


def _year(m: dict):
    for k in ("issued", "published"):
        try:
            return m[k]["date-parts"][0][0]
        except (KeyError, IndexError, TypeError):
            pass
    return None


@router.get("/doi")
def lookup_doi(doi: str = ""):
    doi = doi.strip()
    if not DOI.match(doi):
        raise ApiError(400, "Invalid DOI")
    mailto = get_settings().crossref_mailto
    try:
        r = httpx.get(
            f"https://api.crossref.org/works/{quote(doi, safe='')}",
            params={"mailto": mailto} if mailto else None,
            headers={"User-Agent": "PaperTrail/1.0 (research paper tracker)"},
            timeout=8,
        )
    except httpx.HTTPError:
        raise ApiError(504, "The metadata service didn't respond in time")
    if r.status_code == 404:
        raise ApiError(404, "No record found for that DOI")
    if not r.is_success:
        raise ApiError(502, "The metadata service is unavailable right now")
    m = r.json()["message"]
    return {
        "title": _strip((m.get("title") or [""])[0]),
        "authors": [{"given": a.get("given", ""), "family": a.get("family") or a.get("name", "")} for a in m.get("author", [])],
        "year": _year(m),
        "venue": _strip((m.get("container-title") or [m.get("publisher", "")])[0] or ""),
        "abstract": re.sub(r"^Abstract\s*", "", _strip(m["abstract"]), flags=re.I) if m.get("abstract") else "",
        "url": m.get("URL") or f"https://doi.org/{doi}",
    }
