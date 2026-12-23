# ruff: noqa: E501  (embedded CSS/JS strings read better unwrapped)
"""Reusable pieces of the live dashboard UI (ALG-101).

The one component so far is the **info popover**: an (i) button whose text opens
on hover, keyboard focus or tap. The surface of the page carries numbers and
short labels; every explanation lives behind one of these. A second variant puts
a dotted underline on a label itself, for table and readout rows.

The markup is produced twice on purpose: :func:`info_html` for server-rendered
HTML and the ``info()`` / ``labelTip()`` functions in :data:`INFO_JS` for the
page's client-side renderer. A test pins that both emit the same structure.
"""

from __future__ import annotations

import html as _html
import re

INFO_CSS = """
.ih { position: relative; display: inline-flex; align-items: center; vertical-align: middle; }
.ib {
  all: unset; box-sizing: border-box; cursor: help; width: 18px; height: 18px;
  border: 1.5px solid currentColor; border-radius: 50%; color: var(--muted);
  display: inline-flex; align-items: center; justify-content: center;
  font: italic 700 11px Georgia, serif;
}
.ib:hover, .ih.open .ib { background: currentColor; }
.ib:hover > span, .ih.open .ib > span { color: var(--panel); }
.ib:focus-visible, .tl:focus-visible { outline: 3px solid var(--pen); outline-offset: 2px; }
.pop {
  display: none; position: absolute; top: calc(100% + 8px); left: -4px; z-index: 20;
  width: 260px; max-width: calc(100vw - 24px); padding: 10px 12px; border-radius: 4px;
  background: var(--pop-bg); color: var(--pop-fg); box-shadow: 0 6px 18px rgba(0, 0, 0, 0.3);
  font: 400 0.82rem/1.45 Archivo, system-ui, sans-serif; font-stretch: 100%;
  letter-spacing: 0; text-transform: none; text-align: left; white-space: normal;
}
.ih:not([data-dismissed]):hover > .pop,
.ih:not([data-dismissed]):focus-within > .pop,
.ih.open > .pop { display: block; }
.tl { cursor: help; border-bottom: 1px dotted var(--muted); }
"""

INFO_JS = r"""
var infoSeq = 0;
function info(label, text) {
  var id = "pop" + (++infoSeq);
  return '<span class="ih"><button type="button" class="ib" aria-label="About ' + esc(label) +
    '" aria-describedby="' + id + '"><span>i</span></button><span class="pop" role="tooltip" id="' +
    id + '">' + esc(text) + "</span></span>";
}
function labelTip(label, text) {
  var id = "pop" + (++infoSeq);
  return '<span class="ih"><span class="tl" tabindex="0" aria-describedby="' + id + '">' +
    esc(label) + '</span><span class="pop" role="tooltip" id="' + id + '">' + esc(text) +
    "</span></span>";
}
(function () {
  function all() { return document.querySelectorAll(".ih"); }
  function closeAll(except) {
    var items = all();
    for (var i = 0; i < items.length; i++) {
      if (items[i] !== except) { items[i].classList.remove("open"); }
    }
  }
  function place(ih) {
    var pop = ih.querySelector(".pop");
    if (!pop) { return; }
    pop.style.transform = "";
    var box = pop.getBoundingClientRect(), dx = 0, edge = 8;
    if (box.right > window.innerWidth - edge) { dx = window.innerWidth - edge - box.right; }
    if (box.left + dx < edge) { dx = edge - box.left; }
    if (dx) { pop.style.transform = "translateX(" + Math.round(dx) + "px)"; }
  }
  function show(ih) { ih.removeAttribute("data-dismissed"); place(ih); }
  document.addEventListener("click", function (e) {
    var ih = e.target.closest ? e.target.closest(".ih") : null;
    if (!ih) { closeAll(null); return; }
    closeAll(ih);
    ih.classList.toggle("open");
    show(ih);
  });
  document.addEventListener("mouseover", function (e) {
    var ih = e.target.closest ? e.target.closest(".ih") : null;
    if (ih) { show(ih); }
  });
  document.addEventListener("focusin", function (e) {
    var ih = e.target.closest ? e.target.closest(".ih") : null;
    if (ih) { show(ih); }
  });
  document.addEventListener("mouseout", function (e) {
    var ih = e.target.closest ? e.target.closest(".ih") : null;
    if (ih) { ih.removeAttribute("data-dismissed"); }
  });
  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape") { return; }
    var items = all();
    for (var i = 0; i < items.length; i++) {
      items[i].classList.remove("open");
      items[i].setAttribute("data-dismissed", "");
    }
  });
})();
"""

_ids = iter(range(1, 10**9))


def info_html(label: str, text: str, *, popover_id: str | None = None) -> str:
    """Server-side twin of the JS ``info()`` helper: an (i) button with its popover."""
    pid = popover_id or f"pop-s{next(_ids)}"
    return (
        f'<span class="ih"><button type="button" class="ib" aria-label="About {_html.escape(label)}" '
        f'aria-describedby="{pid}"><span>i</span></button>'
        f'<span class="pop" role="tooltip" id="{pid}">{_html.escape(text)}</span></span>'
    )


_SCRIPT_OR_STYLE = re.compile(r"<(script|style)\b.*?</\1>", re.S)
_POPOVER = re.compile(r'<span class="pop\b[^>]*>.*?</span>', re.S)
_TAG = re.compile(r"<[^>]+>")


def surface_sentences(markup: str, *, min_words: int = 6) -> list[str]:
    """Sentences left on the surface of ``markup`` once popovers are removed.

    The dashboard's copy rule: the surface carries numbers and short labels;
    explanations sit behind an (i). Returns every text run of ``min_words`` or
    more words that ends in a full stop, so a test can fail on a caption.
    """
    stripped = _POPOVER.sub("", _SCRIPT_OR_STYLE.sub("", markup))
    runs = [_html.unescape(t).strip() for t in _TAG.split(stripped)]
    return [r for r in runs if r.endswith(".") and len(r.split()) >= min_words]
