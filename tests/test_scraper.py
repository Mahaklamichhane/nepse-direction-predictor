import pytest

import scraper


class FakeSite:
    """Stands in for the real website, so this test makes no requests."""
    token, company_ids = "old", {"X": 1}

    def __init__(self, failures):
        self.failures, self.opened = failures, 0

    def open_company_page(self, symbol):
        self.opened += 1

    def json(self, *args, **kwargs):
        if self.failures:
            self.failures -= 1
            raise scraper.SessionExpired
        return {"data": [], "recordsTotal": 0}


@pytest.fixture(autouse=True)
def folder(tmp_path, monkeypatch):
    monkeypatch.setattr(scraper, "DATA_DIR", tmp_path)
    monkeypatch.setattr(scraper, "STATE_FILE", tmp_path / "state.json")


def test_an_expired_page_is_reopened_once():
    site, state = FakeSite(1), {}
    scraper.download_company(site, "X", state)
    assert site.opened == 1 and state["X"]["complete"]


def test_a_second_refusal_stops_the_download():
    site = FakeSite(5)
    with pytest.raises(scraper.Blocked):
        scraper.download_company(site, "X", {})
    assert site.opened == 1
