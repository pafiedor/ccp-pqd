from ccp_pqd.levels import normalise_level
from frames import frame


def test_levels():
    d = frame(
        {"report_level": "Clearing_Service"},
        {"ccp_id": "kdpw_ccp", "report_level": "KDPW_CCP S.A."},
        {"report_level": None, "report_level_id": "DefaultFund"},
        {"report_level": "Something else"},
        {"report_level": "ccp"},
        {"ccp_id": "omiclear", "report_level": "Base"},
        {"report_level": "Base"},
    )
    assert list(normalise_level(d)) == [
        "Clearing Service", "CCP", "Default Fund", "Unresolved", "CCP", "CCP", "Unresolved"]
