from ccp_pqd.universe import ccp_ids, load_universe


def test_universe_has_17_ccps_with_unique_ids_and_leis():
    u = load_universe()
    assert len(u) == 17 and u.ccp_id.is_unique and (u.lei.str.len() == 20).all()


def test_ccp_ids_drops_the_ccp_without_files():
    assert "ccp_ro" not in ccp_ids() and "ccp_ro" in ccp_ids(with_files_only=False)
    assert len(ccp_ids()) == 16
