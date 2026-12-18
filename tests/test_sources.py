import datetime as dt

from ccp_pqd.sources import SOURCES, discover, extract_links, period_from_text
from ccp_pqd.universe import ccp_ids


def _never(url):
    raise AssertionError(f"unexpected request: {url}")


def test_extract_links_resolves_relative_urls_and_strips_markup():
    html = '<p><a class="x" href="/files/a%20b.xlsx"><span>PQD</span> 2026 Q1</a> <a href="https://o.example/c.pdf">c</a></p>'
    assert extract_links(html, "https://ccp.example/disclosures/") == [
        ("https://ccp.example/files/a%20b.xlsx", "PQD 2026 Q1"), ("https://o.example/c.pdf", "c")]


def test_period_from_text():
    assert [period_from_text(t) for t in ("PQD 2026 Q2", "Q3-2019", "31 March 2021", "annual")] == [
        "2026Q2", "2019Q3", "2021Q1", ""]


def test_every_universe_ccp_has_a_source():
    assert set(SOURCES) == set(ccp_ids(with_files_only=False))
    assert {s.kind for s in SOURCES.values()} <= {"page", "pattern", "manual"}


def test_manual_sources_say_where_to_look_and_make_no_request():
    for ccp in ("nasdaq_clearing", "skdd_ccp", "bme_clearing", "ccp_ro"):
        assert SOURCES[ccp].kind == "manual" and SOURCES[ccp].note
        assert discover(ccp, _never) == []


def test_ice_pattern_covers_every_quarter_from_2015_without_a_request():
    rows = discover("ice_clear_europe", _never, today=dt.date(2026, 12, 18))
    urls = [r["url"] for r in rows]
    assert urls[0].endswith("/iceu/ICEU_QuantitativeDisclosures_2015Q1.zip")
    assert urls[-1].endswith("/iceu/ICEU_QuantitativeDisclosures_2026Q3.zip") and len(rows) == 47
    assert rows[0] == {"ccp_id": "ice_clear_europe", "period": "2015Q1", "url": urls[0], "label": "pattern",
                       "source_page": SOURCES["ice_clear_europe"].page}


def test_page_source_keeps_only_disclosure_workbooks():
    html = ('<a href="/europe/resources/public-disclosures/CCE_PQD_2026Q2.xlsx">download CCE PQD 2026 Q2</a>'
            '<a href="/europe/fees.xlsx">fees</a><a href="/europe/CCE_PQD_2026Q2.pdf">pdf</a>')
    rows = discover("cboe_clear_europe", lambda url: html)
    assert [(r["period"], r["url"].rsplit("/", 1)[-1]) for r in rows] == [("2026Q2", "CCE_PQD_2026Q2.xlsx")]


def test_lch_page_is_split_between_the_two_ccps():
    html = ('{"Year":"2026 Q2","Url link":"/content/sa-q2.xlsx","Title":"CPMI-IOSCO Quantitative Disclosures - SA"}'
            '{"Year":"2026 Q2","Url link":"/content/ltd-q2.xlsx","Title":"CPMI-IOSCO Quantitative Disclosures - LTD"}'
            '{"Year":"2026","Url link":"/content/report.pdf","Title":"Annual report"}')
    assert [r["url"].rsplit("/", 1)[-1] for r in discover("lch_sa", lambda url: html)] == ["sa-q2.xlsx"]
    ltd = discover("lch_ltd", lambda url: html)
    assert [(r["period"], r["url"].rsplit("/", 1)[-1]) for r in ltd] == [("2026Q2", "ltd-q2.xlsx")]


def test_keler_links_are_read_from_embedded_json():
    html = r'{\"fileName\":\"KELER_CCP_PQD_2024-Q4.xlsx\",\"downloadLink\":\"https:\/\/x.example\/d\/1\"}'
    rows = discover("keler_ccp", lambda url: html)
    assert [(r["period"], r["url"], r["label"]) for r in rows] == [
        ("2024Q4", "https://x.example/d/1", "KELER_CCP_PQD_2024-Q4.xlsx")]
