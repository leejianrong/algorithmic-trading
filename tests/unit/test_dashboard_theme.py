"""ALG-100: the live dashboard ships light and dark, user-selectable, AA contrast."""

from __future__ import annotations

import pytest

from trading.dashboard.live_theme import (
    DARK,
    LIGHT,
    LIVE_STYLE,
    STORAGE_KEY,
    TEXT_PAIRS,
    theme_toggle_html,
)
from trading.dashboard.live_view import render_live_html


def _lum(hex_colour: str) -> float:
    rgb = [int(hex_colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _contrast(a: str, b: str) -> float:
    hi, lo = sorted((_lum(a), _lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_both_themes_define_the_same_tokens() -> None:
    assert LIGHT.keys() == DARK.keys()


@pytest.mark.parametrize("theme_name,theme", [("light", LIGHT), ("dark", DARK)])
@pytest.mark.parametrize("fg,bg", TEXT_PAIRS)
def test_text_pairs_reach_wcag_aa(theme_name: str, theme: dict[str, str], fg: str, bg: str) -> None:
    ratio = _contrast(theme[fg], theme[bg])
    assert ratio >= 4.5, f"{theme_name}: {fg} on {bg} is {ratio:.2f}:1"


def test_stylesheet_follows_the_os_until_a_choice_is_made() -> None:
    assert "@media (prefers-color-scheme: dark)" in LIVE_STYLE
    assert ":root:not([data-theme])" in LIVE_STYLE
    assert ':root[data-theme="dark"]' in LIVE_STYLE
    assert ':root[data-theme="light"]' in LIVE_STYLE


def test_page_applies_the_stored_choice_before_first_paint() -> None:
    page = render_live_html({"out_dir": "x", "state": None, "chart": None})
    head = page.split("</head>")[0]
    assert STORAGE_KEY in head
    assert "data-theme" in head


def test_toggle_offers_system_light_and_dark_as_buttons() -> None:
    html = theme_toggle_html()
    for choice in ("system", "light", "dark"):
        assert f'data-theme-choice="{choice}"' in html
    assert html.count("<button") == 3
    assert 'aria-pressed="false"' in html
