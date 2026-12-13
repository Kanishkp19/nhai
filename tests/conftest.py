import pytest

from dpr.db.store import Store


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "t.sqlite")
