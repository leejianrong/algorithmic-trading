# ruff: noqa: E501  (embedded CSS/JS strings read better unwrapped)
"""Colour tokens, stylesheet and theme toggle for the live dashboard (ALG-100).

The design (the "recorder" look) ships in light and dark. Tokens live here as
two dicts so one place feeds the stylesheet *and* the contrast test that keeps
every text pair at WCAG AA in both themes. The page follows the OS setting
until the viewer picks Light or Dark; the pick is kept in ``localStorage`` and
applied by a tiny script in ``<head>``, before first paint, so a reload never
flashes the other theme.

Fonts are named with system fallbacks and loaded from Google Fonts by
:data:`FONT_LINKS`; offline, the page still renders in the fallbacks.
"""

from __future__ import annotations

STORAGE_KEY = "trading-dashboard-theme"

LIGHT: dict[str, str] = {
    "bg": "#E6ECE8",
    "panel": "#F5F8F6",
    "ink": "#0F2420",
    "muted": "#3E5750",
    "border": "#C5D3CC",
    "line": "#7E948C",
    "grid-minor": "#D5E0DA",
    "grid-major": "#A9BDB4",
    "pen": "#1D3FD1",
    "buy": "#0E6B58",
    "sell": "#B3261E",
    "warn": "#8A3B05",
    "ok-bg": "#0E7C66",
    "ok-fg": "#FFFFFF",
    "watch-bg": "#F2A33A",
    "watch-fg": "#1F1300",
    "bad-bg": "#B3261E",
    "bad-fg": "#FFFFFF",
    "unk-bg": "#C5D3CC",
    "unk-fg": "#1E322C",
    "board": "#0F2420",
    "pop-bg": "#0F2420",
    "pop-fg": "#F5F8F6",
    "halt-bg": "#FBE3E0",
    "halt-ink": "#8F1B14",
}

DARK: dict[str, str] = {
    "bg": "#0B1512",
    "panel": "#12201B",
    "ink": "#E4EEE9",
    "muted": "#9DB5AB",
    "border": "#24382F",
    "line": "#5B7468",
    "grid-minor": "#1A2B25",
    "grid-major": "#2B4238",
    "pen": "#8EA2FF",
    "buy": "#3FCBA8",
    "sell": "#FF7A6E",
    "warn": "#F2A33A",
    "ok-bg": "#127A64",
    "ok-fg": "#FFFFFF",
    "watch-bg": "#F2A33A",
    "watch-fg": "#1F1300",
    "bad-bg": "#C93A30",
    "bad-fg": "#FFFFFF",
    "unk-bg": "#24382F",
    "unk-fg": "#C9D9D2",
    "board": "#050B09",
    "pop-bg": "#E4EEE9",
    "pop-fg": "#0B1512",
    "halt-bg": "#3A1814",
    "halt-ink": "#FFA79E",
}

# Pairs (foreground token, background token) that carry text; each must reach
# WCAG AA (4.5:1) in both themes. `tests/unit/test_dashboard_theme.py` checks.
TEXT_PAIRS: tuple[tuple[str, str], ...] = (
    ("ink", "bg"),
    ("ink", "panel"),
    ("muted", "bg"),
    ("muted", "panel"),
    ("pen", "panel"),
    ("buy", "panel"),
    ("sell", "panel"),
    ("warn", "panel"),
    ("ok-fg", "ok-bg"),
    ("watch-fg", "watch-bg"),
    ("bad-fg", "bad-bg"),
    ("unk-fg", "unk-bg"),
    ("pop-fg", "pop-bg"),
    ("halt-ink", "halt-bg"),
)

FONT_LINKS = (
    '<link rel="preconnect" href="https://fonts.googleapis.com" />'
    '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />'
    '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?'
    "family=Archivo:wdth,wght@62..125,400..800"
    '&family=Martian+Mono:wdth,wght@75..112,300..700&display=swap" />'
)

# Runs in <head> before the stylesheet paints, so the stored choice wins at once.
HEAD_SCRIPT = (
    "try{var t=localStorage.getItem('" + STORAGE_KEY + "');"
    "if(t==='light'||t==='dark'){document.documentElement.setAttribute('data-theme',t);}}"
    "catch(e){}"
)

# Click handling for the three-way control rendered by :func:`theme_toggle_html`.
TOGGLE_SCRIPT = (
    r"""
(function () {
  var KEY = '"""
    + STORAGE_KEY
    + r"""';
  var root = document.documentElement;
  var buttons = document.querySelectorAll('[data-theme-choice]');
  function current() {
    var t = null;
    try { t = localStorage.getItem(KEY); } catch (e) { t = null; }
    return t === 'light' || t === 'dark' ? t : 'system';
  }
  function paint() {
    var c = current();
    for (var i = 0; i < buttons.length; i++) {
      buttons[i].setAttribute(
        'aria-pressed', buttons[i].getAttribute('data-theme-choice') === c ? 'true' : 'false'
      );
    }
  }
  function choose(c) {
    try {
      if (c === 'system') { localStorage.removeItem(KEY); } else { localStorage.setItem(KEY, c); }
    } catch (e) { /* storage blocked: the choice lasts until reload */ }
    if (c === 'system') { root.removeAttribute('data-theme'); } else { root.setAttribute('data-theme', c); }
    paint();
  }
  for (var i = 0; i < buttons.length; i++) {
    buttons[i].addEventListener('click', function (e) {
      choose(e.currentTarget.getAttribute('data-theme-choice'));
    });
  }
  paint();
})();
"""
)


def theme_toggle_html() -> str:
    """The System / Light / Dark control (a group of toggle buttons)."""
    buttons = "".join(
        f'<button type="button" class="theme-btn" data-theme-choice="{c}" aria-pressed="false">'
        f"{label}</button>"
        for c, label in (("system", "System"), ("light", "Light"), ("dark", "Dark"))
    )
    return f'<div class="theme-toggle" role="group" aria-label="Colour theme">{buttons}</div>'


def _vars(tokens: dict[str, str], indent: str) -> str:
    return "".join(f"{indent}--{name}: {value};\n" for name, value in tokens.items())


def _build_style() -> str:
    return (
        ":root {\n  color-scheme: light dark;\n"
        + _vars(LIGHT, "  ")
        + "}\n"
        + "@media (prefers-color-scheme: dark) {\n  :root:not([data-theme]) {\n"
        + _vars(DARK, "    ")
        + "  }\n}\n"
        + ':root[data-theme="light"] { color-scheme: light; }\n'
        + ':root[data-theme="dark"] {\n  color-scheme: dark;\n'
        + _vars(DARK, "  ")
        + "}\n"
        + _BASE
    )


_BASE = """
* { box-sizing: border-box; }
a { color: var(--pen); }
body {
  margin: 0; padding: 24px 32px 56px; background: var(--bg); color: var(--ink);
  font: 15px/1.5 Archivo, system-ui, -apple-system, Segoe UI, Roboto, Helvetica, Arial, sans-serif;
}
.wrap { max-width: 1360px; margin: 0 auto; }
.num, .tile-value, .fact-value, td, pre.log {
  font-family: "Martian Mono", ui-monospace, Menlo, Consolas, monospace;
  font-variant-numeric: tabular-nums;
}
.topbar { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-start; gap: 12px; }
h1 { font-size: 1.75rem; font-weight: 700; font-stretch: 80%; letter-spacing: -0.01em; margin: 0 0 4px; }
h2 { font-size: 1.1rem; font-weight: 700; font-stretch: 80%; margin: 0 0 12px; }
.sub { color: var(--muted); margin: 0 0 20px; font-size: 0.85rem; }
.theme-toggle { display: inline-flex; border: 1px solid var(--line); border-radius: 6px; overflow: hidden; }
.theme-btn {
  all: unset; box-sizing: border-box; cursor: pointer; padding: 6px 12px; color: var(--muted);
  font: 700 0.72rem Archivo, system-ui, sans-serif; font-stretch: 80%;
  text-transform: uppercase; letter-spacing: 0.08em;
}
.theme-btn + .theme-btn { border-left: 1px solid var(--line); }
.theme-btn[aria-pressed="true"] { background: var(--ink); color: var(--bg); }
.theme-btn:focus-visible, a:focus-visible { outline: 3px solid var(--pen); outline-offset: 2px; }
.panel {
  background: var(--panel); border: 1px solid var(--line); border-radius: 6px;
  padding: 16px 18px; margin-bottom: 16px;
}
.facts { display: flex; flex-wrap: wrap; gap: 18px 32px; }
.fact { display: flex; flex-direction: column; }
.fact-label {
  color: var(--muted); font-size: 0.72rem; font-weight: 700; font-stretch: 80%;
  text-transform: uppercase; letter-spacing: 0.08em;
}
.fact-value { font-size: 1.02rem; font-weight: 600; }
.tiles { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 12px; }
.tile { border: 1px solid var(--border); border-radius: 4px; padding: 12px 14px; }
.tile-label { color: var(--muted); font-size: 0.78rem; }
.tile-value { font-size: 1.15rem; font-weight: 600; margin-top: 4px; }
.chart { width: 100%; height: auto; display: block; }
.chart .frame { fill: var(--panel); stroke: var(--ink); stroke-width: 1.5; }
.chart .equity {
  fill: none; stroke: var(--pen); stroke-width: 3; stroke-linejoin: round;
  vector-effect: non-scaling-stroke;
}
.chart .axis { fill: var(--muted); font-size: 11px; }
.table-wrap { overflow-x: auto; }
table { border-collapse: collapse; width: 100%; font-size: 0.85rem; }
th, td { text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--border); white-space: nowrap; }
th {
  color: var(--muted); font-weight: 700; font-size: 0.72rem; font-stretch: 80%;
  text-transform: uppercase; letter-spacing: 0.08em; border-bottom: 2px solid var(--ink);
}
.side { font-weight: 600; }
.side.buy { color: var(--buy); }
.side.sell { color: var(--sell); }
.muted { color: var(--muted); }
.conn-banner, .warn {
  background: var(--halt-bg); color: var(--halt-ink); border: 1px solid var(--halt-ink);
  border-radius: 4px; padding: 8px 14px; margin-bottom: 14px; font-size: 0.85rem;
}
.badge {
  display: inline-block; padding: 2px 10px; border-radius: 3px;
  font-size: 0.72rem; font-weight: 700; font-stretch: 80%;
  text-transform: uppercase; letter-spacing: 0.08em;
}
.badge.ok { background: var(--ok-bg); color: var(--ok-fg); }
.badge.halted { background: var(--bad-bg); color: var(--bad-fg); }
pre.log {
  white-space: pre-wrap; word-break: break-word; font-size: 0.8rem;
  max-height: 360px; overflow-y: auto; margin: 0;
}
@media (prefers-reduced-motion: reduce) { * { transition: none !important; animation: none !important; } }
"""

LIVE_STYLE = _build_style()
