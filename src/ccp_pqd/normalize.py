"""Reading values the way CCPs actually write them.

The disclosure template is common, but each CCP fills it in its own way: field codes written 4.1.1, 4_1_1
or 4,1,1; dates in ISO, day-first, month-first or Excel serial form; decimal commas; periods given in the
filename as 2026Q2, Q2-2026, 2q2026 or 30-June-2026. These functions map all of them to one form.
"""
from __future__ import annotations

import datetime as dt
import os
import re

_CODE = re.compile(r"^\s*(\d{1,2})[._,](\d+)(?:[._,](\d+))?(?:[._,](\d+))?[._,]?\s*([a-z])?\s*$", re.IGNORECASE)

_KEY_COLUMNS = {
    "reportdate": "report_date",
    "reportlevel": "report_level",
    "reportlevelidentifier": "report_level_id",
    "currency": "currency",
    "description": "description",
    "ccplink": "ccp_link",
    "system": "system",
    "defaultfund": "description",
}

_DATE_FORMATS = ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%d/%m/%Y", "%m/%d/%Y", "%d.%m.%Y", "%Y%m%d",
                 "%d-%m-%Y", "%d-%b-%Y", "%d %B %Y")

_NUMBER = re.compile(r"^-?\d+(\.\d+)?([eE][-+]?\d+)?$")

# (pattern, True when the year is the first group)
_PERIOD_PATTERNS = (
    (re.compile(r"(20\d\d)\s*[-_ ]?\s*Q([1-4])", re.IGNORECASE), True),
    (re.compile(r"Q([1-4])\s*[-_ ]?\s*(20\d\d)", re.IGNORECASE), False),
    (re.compile(r"([1-4])Q(20\d\d)", re.IGNORECASE), False),
)
_MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september",
           "october", "november", "december")
_MONTH_YEAR = re.compile(rf"({'|'.join(_MONTHS)})[-_ ]?(20\d\d)", re.IGNORECASE)


def norm_code(header) -> str | None:
    """Field code in dotted form ('4.1.1', '4.4a'), or None if the header is not a field code."""
    m = _CODE.match(str(header))
    if not m:
        return None
    return ".".join(p for p in m.groups()[:4] if p) + (m.group(5) or "")


def key_name(header) -> str | None:
    """Standard name of an identifying column ('Report Date' -> 'report_date'), or None."""
    k = re.sub(r"[\s_]", "", str(header)).lower()
    return _KEY_COLUMNS.get(re.sub(r"1$", "", k))


def is_blank(value) -> bool:
    return value is None or str(value).strip() in ("", "None", "nan")


def to_date(value) -> str:
    """ISO date where the value can be read as one; otherwise its first ten characters, unchanged."""
    if isinstance(value, (dt.date, dt.datetime)):
        return value.strftime("%Y-%m-%d")
    s = str(value).strip()
    if re.match(r"^\d{5}(\.0)?$", s):  # Excel serial number
        return (dt.date(1899, 12, 30) + dt.timedelta(days=int(float(s)))).isoformat()
    for fmt in _DATE_FORMATS:
        try:
            return dt.datetime.strptime(s[:19], fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return s[:10]


def to_num(value) -> float | None:
    """Number, reading decimal commas, thousands separators, percent signs and (negatives); else None."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    s = str(value).strip().replace("%", "").replace(" ", "").replace("\u00a0", "")
    if re.match(r"^-?\d+,\d{1,2}$", s) or re.match(r"^-?\d{1,3}(\.\d{3})+,\d+$", s):  # decimal comma
        s = s.replace(".", "").replace(",", ".")
    else:
        s = s.replace(",", "")
    if s.startswith("(") and s.endswith(")"):
        s = "-" + s[1:-1]
    return float(s) if _NUMBER.match(s) else None


def file_period(filename: str) -> str:
    """Reporting quarter stated in a filename ('2026Q2'), or '' when it states none."""
    name = os.path.basename(str(filename))
    for pattern, year_first in _PERIOD_PATTERNS:
        m = pattern.search(name)
        if m:
            a, b = m.groups()
            return f"{a}Q{b}" if year_first else f"{b}Q{a}"
    m = _MONTH_YEAR.search(name)
    if m:
        return f"{m.group(2)}Q{(_MONTHS.index(m.group(1).lower())) // 3 + 1}"
    return ""


def quarter_from_date(text) -> str | None:
    """Quarter for a quarter-end date, tolerating day-first, month-first and impossible days; else None."""
    s = str(text).strip()
    candidates = []
    m = re.match(r"^(\d{4})-(\d\d)-(\d\d)", s)
    if m:
        candidates.append((int(m[1]), int(m[2]), int(m[3])))
    m = re.match(r"^(\d\d?)[/.\-](\d\d?)[/.\-](\d{4})", s)
    if m:
        a, b, y = int(m[1]), int(m[2]), int(m[3])
        candidates += [(y, a, b), (y, b, a)]  # month-first, then day-first
    for y, month, day in candidates:
        if month in (3, 6, 9, 12) and 20 <= day <= 31:
            return f"{y}Q{month // 3}"
    return None
