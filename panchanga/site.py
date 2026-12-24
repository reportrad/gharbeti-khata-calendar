"""
Finds and downloads the national Panchanga of the Nepal Panchanga Nirnayak Bikas Samiti, the government's calendar
committee. Its home page links "२०८३ सालको पञ्चाङ्ग", and that page names the PDF in "var pdf = '...'". The committee
publishes one year at a time, about Baisakh 1 to 14 of that year.
"""
import html
import re
import urllib.error
import urllib.request
from typing import Dict, Iterable, Optional
from urllib.parse import quote, urljoin, urlsplit

HOSTS = ("npns.gov.np", "www.npns.gov.np")  # one of them often answers when the other doesn't
_PAGE_LIMIT = 3 * 1024 * 1024
_PDF_LIMIT = 80 * 1024 * 1024
_USER_AGENT = "panchanga-reader/1"
_LINK = re.compile(r"<a\b[^>]*?href\s*=\s*[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", re.S | re.I)
_PDF_ADDRESS = re.compile(r"var\s+pdf\s*=\s*[\"']([^\"']+)[\"']")
_NEPALI_DIGITS = str.maketrans("0123456789", "०१२३४५६७८९")


class SiteProblem(Exception):
    """The committee's site didn't answer, or not as expected. It is tried again on the next run."""


def is_government(address: str) -> bool:
    """Only the government's own sites, over an encrypted connection."""
    parts = urlsplit(address)
    host = (parts.hostname or "").lower()
    return parts.scheme == "https" and (host == "gov.np" or host.endswith(".gov.np"))


class _StayWithGovernment(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not is_government(newurl):
            raise SiteProblem(f"sent on to an address outside gov.np: {newurl[:200]}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_opener = urllib.request.build_opener(_StayWithGovernment)


def fetch(address: str, limit: int, seconds: float = 60) -> bytes:
    if not is_government(address):
        raise SiteProblem(f"not an address of the government: {address[:200]}")
    request = urllib.request.Request(quote(address, safe=":/%?=&#~+,;@!$'()*"), headers={"User-Agent": _USER_AGENT})
    try:
        with _opener.open(request, timeout=seconds) as answer:
            data = answer.read(limit + 1)
    except OSError as problem:  # no connection, a time-out, a certificate problem or an error page
        raise SiteProblem(f"{address[:200]}: {problem}") from problem
    if len(data) > limit:
        raise SiteProblem(f"{address[:200]}: larger than {limit // (1024 * 1024)} MB")
    return data


def _page(address: str) -> str:
    """A page of the committee's site, from whichever of its two names answers."""
    parts = urlsplit(address)
    problems = []
    for host in HOSTS if parts.hostname in HOSTS else (parts.hostname,):
        try:
            return fetch(parts._replace(netloc=host).geturl(), _PAGE_LIMIT).decode("utf-8", "replace")
        except SiteProblem as problem:
            problems.append(str(problem))
    raise SiteProblem("; ".join(problems))


def year_pages(home: str, years: Iterable[int], address: str) -> Dict[int, str]:
    """The page of each of these years that the home page links to."""
    titles = {f"{year} सालको पञ्चाङ्ग".translate(_NEPALI_DIGITS).replace(" ", ""): year for year in years}
    found: Dict[int, str] = {}
    for href, inside in _LINK.findall(home):
        text = "".join(html.unescape(re.sub(r"<[^>]+>", " ", inside)).split())
        year = titles.get(text)
        if year and year not in found:
            found[year] = urljoin(address, html.unescape(href.strip()))
    return found


def pdf_address(page: str, address: str) -> Optional[str]:
    match = _PDF_ADDRESS.search(page)
    return urljoin(address, html.unescape(match[1].strip())) if match else None


def find_pdfs(years: Iterable[int]) -> Dict[int, str]:
    """The address of the PDF of each of these years that is online now."""
    home = f"https://{HOSTS[0]}/"
    found = {}
    for year, address in year_pages(_page(home), years, home).items():
        pdf = pdf_address(_page(address), address)
        if pdf is None or not is_government(pdf):
            raise SiteProblem(f"the page for {year} names no PDF: {address}")
        found[year] = pdf
    return found


def download(address: str) -> bytes:
    data = fetch(address, _PDF_LIMIT, seconds=180)
    if not data.startswith(b"%PDF"):
        raise SiteProblem(f"not a PDF: {address[:200]}")
    return data
