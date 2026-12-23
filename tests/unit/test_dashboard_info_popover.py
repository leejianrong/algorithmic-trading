"""ALG-101: the (i) popover, and the copy rule it exists to enforce."""

from __future__ import annotations

from trading.dashboard.live_components import (
    INFO_JS,
    info_html,
    surface_sentences,
)
from trading.dashboard.live_view import render_live_html

_PAYLOAD = {"out_dir": "x", "state": None, "chart": None}


def test_info_button_is_a_labelled_button_tied_to_its_tooltip() -> None:
    out = info_html("slippage", "Mean is 3x the model.", popover_id="p1")
    assert '<button type="button" class="ib" aria-label="About slippage"' in out
    assert 'aria-describedby="p1"' in out
    assert 'role="tooltip" id="p1"' in out


def test_text_is_escaped() -> None:
    out = info_html("x<y", "<script>alert(1)</script>", popover_id="p")
    assert "<script>" not in out
    assert "&lt;script&gt;" in out


def test_server_and_client_helpers_share_class_names_and_aria() -> None:
    server = info_html("a", "b", popover_id="p")
    for name in ("ih", "ib", "pop"):
        assert f'class="{name}"' in server
        assert name in INFO_JS
    for attr in ('role="tooltip"', "aria-describedby", "aria-label"):
        assert attr in server
        assert attr.split("=")[0] in INFO_JS


def test_keyboard_touch_and_escape_are_wired() -> None:
    assert "focusin" in INFO_JS and "click" in INFO_JS
    assert '"Escape"' in INFO_JS
    assert "data-dismissed" in INFO_JS
    page = render_live_html(_PAYLOAD)
    assert ".ih:not([data-dismissed]):focus-within > .pop" in page


def test_the_page_title_explains_itself_behind_an_info_button_not_a_caption() -> None:
    page = render_live_html(_PAYLOAD)
    assert "cannot place orders" in page
    assert surface_sentences(page) == []


def test_surface_sentences_flags_a_caption_and_ignores_popovers() -> None:
    caption = "<h2>Slippage</h2><p>Dot is what happened and the line is what the model assumed.</p>"
    assert surface_sentences(caption) == [
        "Dot is what happened and the line is what the model assumed."
    ]
    hidden = "<h2>Slippage</h2>" + info_html(
        "slippage", "Dot is what happened and the line is the model."
    )
    assert surface_sentences(hidden) == []
