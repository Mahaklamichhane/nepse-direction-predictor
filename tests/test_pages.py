from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("page", ["home", "charts", "accuracy", "upload"])
def test_page_opens(page):
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=90).run()
    if page != "home":
        app.switch_page(f"views/{page}.py").run()
    assert not app.exception
    assert any("Not investment advice" in m.value for m in app.markdown)


def test_upload_adds_a_company_and_explains_a_bad_file():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=90).run()
    app.switch_page("views/upload.py").run()
    app.selectbox[1].set_value("A new company").run()
    app.text_input[0].set_value("TEST1").run()
    app.file_uploader[0].set_value(("bad.csv", b"date,close\n2026-01-01,5\n", "text/csv")).run()
    app.button[0].click().run()
    assert "Missing column" in app.error[0].value
    good = (ROOT / "data" / "NEPSE.csv").read_bytes()
    app.file_uploader[0].set_value(("good.csv", good, "text/csv")).run()
    app.button[0].click().run()
    assert not app.exception and "TEST1 updated" in app.success[0].value
    app.selectbox[0].set_value("TEST1").run()
    app.switch_page("views/home.py").run()
    assert not app.exception and any("Chance of UP" in m.value for m in app.markdown)
