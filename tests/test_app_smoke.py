from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_dashboard_renders_without_errors():
    app = AppTest.from_file(
        Path(__file__).resolve().parents[1] / "app.py",
        default_timeout=30,
    ).run()

    assert not app.exception
    app.button[0].click().run()
    assert not app.exception
    assert "Investment Portfolio Analysis" in app.session_state["analysis_result"]["report"]
