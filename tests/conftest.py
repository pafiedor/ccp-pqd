import pytest

from ccp_pqd.workdir import Workdir


@pytest.fixture
def wd(tmp_path):
    return Workdir.at(tmp_path)
