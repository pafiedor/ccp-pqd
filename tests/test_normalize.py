import datetime as dt

import pytest

from ccp_pqd.normalize import (
    file_period,
    is_blank,
    key_name,
    norm_code,
    quarter_from_date,
    to_date,
    to_num,
)


@pytest.mark.parametrize("h,want", [
    ("4.1.1", "4.1.1"), ("4_1_1", "4.1.1"), ("4,1,1", "4.1.1"),
    ("6.5.1.1", "6.5.1.1"), ("4_4a", "4.4a"), ("ReportDate", None)])
def test_norm_code(h, want):
    assert norm_code(h) == want


@pytest.mark.parametrize("h,want", [
    ("Report Date", "report_date"), ("ReportLevelIdentifier", "report_level_id"),
    ("Currency1", "currency"), ("DefaultFund", "description"), ("4.1.1", None)])
def test_key_name(h, want):
    assert key_name(h) == want


@pytest.mark.parametrize("v,want", [
    (None, True), ("", True), ("  ", True), ("nan", True), ("None", True), (0, False), ("x", False)])
def test_is_blank(v, want):
    assert is_blank(v) is want


@pytest.mark.parametrize("v,want", [
    ("45107", "2023-06-30"), ("30/06/2026", "2026-06-30"), ("06/30/2026", "2026-06-30"),
    ("2026-06-31", "2026-06-31"), (dt.date(2026, 3, 31), "2026-03-31")])
def test_to_date(v, want):
    assert to_date(v) == want


@pytest.mark.parametrize("v,want", [
    ("1.234,56", 1234.56), ("12,5", 12.5), ("1,234,567", 1234567.0), ("(500)", -500.0),
    ("12%", 12.0), ("n/a", None), (True, None), (7, 7.0)])
def test_to_num(v, want):
    assert to_num(v) == want


@pytest.mark.parametrize("f,want", [
    ("CCE_PQD_2026Q2.xlsx", "2026Q2"), ("bme-clearing-clearing-pqd-2026q1.xlsx", "2026Q1"),
    ("Q3_2019_disclosure.xlsx", "2019Q3"), ("4q2020.xlsx", "2020Q4"),
    ("CPMI-IOSCO-Quantitative-Disclosure-31-March-2021.xlsx", "2021Q1"),
    ("CCG_Quantitative_Disclosure.xlsx", "")])
def test_file_period(f, want):
    assert file_period(f) == want


@pytest.mark.parametrize("s,want", [
    ("2026-06-31", "2026Q2"), ("2026-06-15", None), ("3/31/2021", "2021Q1"),
    ("31/03/2021", "2021Q1"), ("2026-05-31", None)])
def test_quarter_from_date(s, want):
    assert quarter_from_date(s) == want
