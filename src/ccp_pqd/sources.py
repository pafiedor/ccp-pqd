"""Where each CCP publishes its disclosure files, and how to list them.

Three kinds of source. A 'page' source is a web page whose links are filtered for disclosure workbooks. A
'pattern' source has predictable file addresses, so no page is read. A 'manual' source has no stable way to
list its files: they are downloaded by hand into raw/<ccp_id>/ and the note says where they are published.

Pages change. When a page source stops returning files, its entry here is the one place to fix.
"""
from __future__ import annotations

import datetime as dt
import html
import re
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urljoin

_QUARTER = (re.compile(r"(20\d\d)[\s\-_]*q([1-4])", re.I), re.compile(r"q([1-4])[\s\-_]*(20\d\d)", re.I))
_QUARTER_END_MONTH = re.compile(r"(march|june|september|december)\D{0,3}(20\d\d)", re.I)
_MONTH_QUARTER = {"march": 1, "june": 2, "september": 3, "december": 4}
_ANCHOR = re.compile(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', re.S | re.I)
_FIRST_ICE_YEAR = 2015


@dataclass(frozen=True)
class Source:
    ccp_id: str
    kind: str  # page | pattern | manual
    page: str
    note: str = ""
    url_pattern: str = ""  # page sources: a link is kept when its address matches
    style: str = "links"  # how the page lists its files: links | blob | lseg | keler


def _page(ccp_id, page, url_pattern, style="links", note=""):
    return Source(ccp_id, "page", page, note, url_pattern, style)


def _manual(ccp_id, page, note):
    return Source(ccp_id, "manual", page, note)


_LSEG = "https://www.lseg.com/en/post-trade/clearing/clearing-resources/ccp-disclosures"
_ICE = "https://www.ice.com/clearing/quarterly-clearing-disclosures"
_BY_HAND = "Download the quarterly workbooks by hand into raw/{}/."

SOURCES: dict[str, Source] = {s.ccp_id: s for s in [
    _page("cboe_clear_europe", "https://clear.cboe.com/europe/resources/documentation/public_disclosures",
          r"(?i)(pqd|quantitat|quantative).*\.xlsx$"),
    _page("euronext_clearing", "https://www.euronext.com/en/clearing/about/statistics",
          r"(?i)quantitative.*\.xlsx$"),
    _page("eurex_clearing", "https://www.eurex.com/ec-en/find/about-us/regulatory-standards",
          r"/resource/blob/[^\"]+\.xlsx$", style="blob"),
    _page("ecc", "https://www.ecc.de/en/about-ecc/corporate-reports", r"(?i)(pqd|iosco|quantitat).*\.xlsx?$",
          note="2020 to 2022 were published as PDF only and are not read."),
    _page("lch_sa", _LSEG, r"(?i)\.xlsx?$", style="lseg"),
    _page("lch_ltd", _LSEG, r"(?i)\.xlsx?$", style="lseg", note="Quarters before 2020 are no longer on the page."),
    Source("ice_clear_europe", "pattern", _ICE,
           url_pattern="https://www.ice.com/publicdocs/iosco_reporting/quantitative_disclosures/iceu/"
                       "ICEU_QuantitativeDisclosures_{period}.zip"),
    Source("ice_clear_nl", "pattern", _ICE,
           url_pattern="https://www.ice.com/publicdocs/iosco_reporting/quantitative_disclosures/icnl/"
                       "ICNL_QuantitativeDisclosures_{period}.zip"),
    _page("keler_ccp", "https://english.kelerkszf.hu/Key%20documents/CPMI%20IOSCO%20Disclosures", r"", style="keler"),
    _page("kdpw_ccp", "https://www.kdpwccp.pl/en/cpmi-iosco-principles-for-financial-market-infrastructures.html",
          r"(?i)(PQD|QD)_20\d\dQ\d.*\.xlsx$"),
    _page("ccp_austria", "https://www.ccpa.at/en/cpmi-iosco/", r"(?i)Statistiken/.*\.xlsx$",
          note="Annual workbooks, one per market from 2025."),
    _page("euronext_clearing_athens", "https://athens.euronext.com/en/about/regulatory/disclosure-ccp",
          r"(?i)Quantitative_Disclosure"),
    _page("omiclear", "https://www.omiclear.pt/en/periodic-reports",
          r"(?i)files/20\d\d-\d\d/20\d\d\.zip$|inline-files/20\d\d\.zip$", note="One archive per year."),
    _manual("nasdaq_clearing", "https://www.nasdaq.com/solutions/about-nasdaq-clearing",
            _BY_HAND.format("nasdaq_clearing")),
    _manual("skdd_ccp", "https://www.skdd-ccp.hr", _BY_HAND.format("skdd_ccp")),
    _manual("bme_clearing", "https://www.bmeclearing.es/ing/Resources/CPMI-IOSCO",
            _BY_HAND.format("bme_clearing")),
    _manual("ccp_ro", "https://www.ccp.ro", "Authorised in July 2026; no disclosure published yet."),
]}


def period_from_text(text: str) -> str:
    """Reporting quarter named in a link or label ('2026Q2'), or '' when none is named."""
    s = html.unescape(str(text)).lower()
    m = _QUARTER[0].search(s)
    if m:
        return f"{m.group(1)}Q{m.group(2)}"
    m = _QUARTER[1].search(s)
    if m:
        return f"{m.group(2)}Q{m.group(1)}"
    m = _QUARTER_END_MONTH.search(s)
    return f"{m.group(2)}Q{_MONTH_QUARTER[m.group(1)]}" if m else ""


def extract_links(html_text: str, base_url: str) -> list[tuple[str, str]]:
    """(absolute address, link text) for every link on a page, markup removed from the text."""
    return [(urljoin(base_url, html.unescape(href).strip()), " ".join(re.sub(r"<[^>]+>", " ", text).split()))
            for href, text in _ANCHOR.findall(html_text)]


def _last_completed_quarter(today: dt.date) -> tuple[int, int]:
    quarter = (today.month - 1) // 3  # quarters completed in this calendar year
    return (today.year, quarter) if quarter else (today.year - 1, 4)


def _row(source: Source, url: str, label: str, period: str | None = None) -> dict:
    return {"ccp_id": source.ccp_id, "period": period if period is not None else period_from_text(f"{label} {url}"),
            "url": url, "label": label, "source_page": source.page}


def discover(ccp_id: str, get: Callable[[str], str], today: dt.date | None = None) -> list[dict]:
    """List the files a CCP publishes. `get(url)` returns the page text; manual sources return []."""
    source = SOURCES[ccp_id]
    if source.kind == "manual":
        return []
    if source.kind == "pattern":
        last = _last_completed_quarter(today or dt.date.today())
        periods = [f"{y}Q{q}" for y in range(_FIRST_ICE_YEAR, last[0] + 1) for q in range(1, 5) if (y, q) <= last]
        return [_row(source, source.url_pattern.format(period=p), "pattern", p) for p in periods]

    text = get(source.page)
    rows, seen = [], set()

    def add(url, label, period=None):
        if url not in seen:
            seen.add(url)
            rows.append(_row(source, url, label, period))

    if source.style == "links":
        for url, label in extract_links(text, source.page):
            if re.search(source.url_pattern, url):
                name = re.sub(r"/[0-9a-f\-]{36}$", "", url).rsplit("/", 1)[-1]
                add(url, label or name, period_from_text(f"{label} {name}"))
    elif source.style == "blob":
        for path in sorted(set(re.findall(r'href="(/resource/blob/[^"]+\.xlsx)"', text))):
            add(urljoin(source.page, path), path.rsplit("/", 1)[-1])
    elif source.style == "lseg":
        for year, link, title in re.findall(r'\{"Year":"([^"]*)","Url link":"([^"]*)","Title":"([^"]*)"\}',
                                            html.unescape(text)):
            if not re.search(source.url_pattern, link) or "Quantitative Disclosures" not in title:
                continue
            is_sa = bool(re.search(r"- SA|lch-sa|/sa-", title + link))
            is_ltd = not is_sa and bool(re.search(r"LTD|ltd", title + link))
            if (ccp_id == "lch_sa" and is_sa) or (ccp_id == "lch_ltd" and is_ltd):
                add(urljoin(source.page, link), title, period_from_text(year))
    elif source.style == "keler":
        unescaped = text.replace('\\"', '"').replace("\\/", "/")
        found = re.findall(r'"fileName":"([^"]+\.xlsx?)","downloadLink":"([^"]+)"', unescaped, re.I)
        for name, link in sorted(found):
            add(link.encode().decode("unicode_escape"), name, period_from_text(name))
    return rows
