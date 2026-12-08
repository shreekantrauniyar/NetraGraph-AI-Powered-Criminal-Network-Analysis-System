"""Headless Streamlit AppTest smoke suite for app.py and all 9 pages."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

ALL_PAGES = [
    "app.py",
    "pages/01_Data_Ingestion.py",
    "pages/02_Entity_Extraction.py",
    "pages/03_Network_Explorer.py",
    "pages/04_Suspect_Profile.py",
    "pages/05_Pattern_Anomaly_Detection.py",
    "pages/06_Geo_Intelligence.py",
    "pages/07_Investigator_Report.py",
    "pages/08_NL_Query.py",
    "pages/09_About_Architecture.py",
]


@pytest.mark.parametrize("rel_path", ALL_PAGES)
def test_all_pages_render_without_exception(rel_path: str) -> None:
    """Every page must boot and render cleanly within 60 seconds with zero exceptions."""
    at = AppTest.from_file(str(PROJECT_ROOT / rel_path), default_timeout=60.0)
    at.run(timeout=60.0)
    assert not at.exception, f"{rel_path} raised exception: {at.exception}"


def test_dashboard_load_demo_case() -> None:
    """Clicking Load Demo Case on app.py highlights the planted ring without errors."""
    at = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=60.0)
    at.run(timeout=60.0)
    assert not at.exception

    # Click the dashboard Load Demo Case button (key="dash_load_demo")
    btn = at.button(key="dash_load_demo")
    btn.click().run(timeout=60.0)
    assert not at.exception, f"Load Demo Case raised exception: {at.exception}"
    assert at.session_state["demo_loaded"] is True
    assert any("Demo Case Active" in s.value for s in at.success)


def test_entity_extraction_empty_input() -> None:
    """Empty custom text and clicking Add to Graph must degrade gracefully."""
    at = AppTest.from_file(str(PROJECT_ROOT / "pages/02_Entity_Extraction.py"), default_timeout=60.0)
    at.run(timeout=60.0)
    assert not at.exception

    at.radio[0].set_value("Paste Custom FIR / Intelligence Text").run(timeout=60.0)
    assert not at.exception

    at.text_area[0].set_value("").run(timeout=60.0)
    assert not at.exception

    # Click Add Extracted Entities button on empty text -> should warn, not crash
    add_btns = [b for b in at.button if "Add Extracted" in b.label]
    assert add_btns, "Expected Add Extracted Entities button"
    add_btns[0].click().run(timeout=60.0)
    assert not at.exception


def test_nl_query_empty_and_all_examples() -> None:
    """Test empty query input and every quick example button on NL Query page."""
    at = AppTest.from_file(str(PROJECT_ROOT / "pages/08_NL_Query.py"), default_timeout=60.0)
    at.run(timeout=60.0)
    assert not at.exception

    # Empty input test
    at.text_input(key="nl_query_box").set_value("").run(timeout=60.0)
    assert not at.exception

    # Click each of the 8 quick example buttons
    for idx in range(8):
        at.button(key=f"ex_{idx}").click().run(timeout=60.0)
        assert not at.exception, f"Example query button ex_{idx} raised exception: {at.exception}"
        assert len(at.success) >= 1, f"Expected result banner for example ex_{idx}"


def test_suspect_profile_three_suspects() -> None:
    """Select 3 different suspects on Suspect Profile page and assert clean rendering."""
    at = AppTest.from_file(str(PROJECT_ROOT / "pages/04_Suspect_Profile.py"), default_timeout=60.0)
    at.run(timeout=60.0)
    assert not at.exception

    for idx in (0, 2, 7):
        at.selectbox[0].select_index(idx).run(timeout=60.0)
        assert not at.exception, f"Suspect index {idx} raised exception: {at.exception}"
