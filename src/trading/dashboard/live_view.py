# ruff: noqa: E501  (embedded CSS/JS strings read better unwrapped)
"""Render a live-session payload into a self-polling HTML page (ADR-0075).

This is the live counterpart to :mod:`trading.dashboard.static_export`: instead
of one finished ``result.json`` rendered once, this page's whole point is to
keep reflecting a session that is still changing. It embeds an initial
snapshot exactly the way :func:`static_export.render_html` embeds ``RUN_DATA``
(so the first paint needs no round trip), then polls ``GET /api/live`` — the
route :func:`trading.dashboard.server.create_live_app` adds — every few
seconds and re-renders in place.

Unlike the static export, **this page is meaningless without JavaScript**: a
live view that cannot poll is just a stale screenshot, so there is no
server-side-only fallback here. All rendering — the initial paint and every
subsequent poll — goes through the *same* small inline JavaScript function, so
there is exactly one templating language to keep in sync with
:mod:`trading.dashboard.live_payload`'s payload shape, not two.

CSS comes from :mod:`trading.dashboard.live_theme`: the recorder design in
light and dark, with a System/Light/Dark toggle (ALG-100). The finished-run
export keeps its own stylesheet.
"""

from __future__ import annotations

import json
from typing import Any

from trading.dashboard.live_chart import CHART_CSS, CHART_JS
from trading.dashboard.live_components import INFO_CSS, INFO_JS, info_html
from trading.dashboard.live_panels import PANELS_CSS, PANELS_JS
from trading.dashboard.live_theme import (
    FONT_LINKS,
    HEAD_SCRIPT,
    LIVE_STYLE,
    TOGGLE_SCRIPT,
    theme_toggle_html,
)

# How often the page re-fetches `/api/live`. Every read is a handful of small
# local file reads (`trading.dashboard.live_payload`), so this errs toward
# "responsive" rather than "gentle on a server" — there is exactly one client.
POLL_INTERVAL_MS = 5000


_TAB_CSS = """
.tabs { display: flex; flex-wrap: wrap; gap: 12px; margin: 12px 0 20px; }
.tab {
  display: flex; flex-direction: column; gap: 3px; min-width: 250px; padding: 10px 16px;
  background: var(--panel); border: 1px solid var(--line); border-radius: 4px;
  color: var(--ink); text-decoration: none;
}
.tab.ghost { border-style: dashed; justify-content: center; }
.tab-state.unknown { color: var(--muted); }
.tab.active { border: 2px solid var(--ink); padding: 9px 15px; }
.eng {
  font: 700 0.75rem Archivo, system-ui, sans-serif; font-stretch: 78%;
  text-transform: uppercase; letter-spacing: 0.08em;
}
.tab-detail { font-size: 0.9rem; font-weight: 600; }
.tab-state { font-size: 0.85rem; font-weight: 600; color: var(--muted); }
.tab-state.ok { color: var(--buy); }
.tab-state.bad { color: var(--sell); }
"""

_TITLE_INFO = info_html(
    "this dashboard",
    "Reads the files the session writes. It cannot place orders or touch the run.",
    popover_id="pop-title",
)


def _embed_json(payload: dict[str, Any]) -> str:
    """Serialize ``payload`` for a ``<script type="application/json">`` block.

    Same escaping :func:`static_export._embed_json` uses: ``<``/``>``/``&`` are
    replaced with their ``\\uXXXX`` forms so no ``</script>`` sequence in a log
    line or symbol can break out of the element, while the result is still
    valid JSON ``JSON.parse`` reads back unchanged.
    """
    raw = json.dumps(payload, indent=2)
    return raw.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def _render_script(poll_interval_ms: int) -> str:
    """The one inline script that renders both the initial paint and every poll."""
    return (
        f"var POLL_INTERVAL_MS = {poll_interval_ms};\n"
        + r"""
function esc(s) {
  return String(s).replace(/[&<>"']/g, function (c) {
    return {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c];
  });
}
function money(v) {
  if (v === null || v === undefined || isNaN(v)) { return "n/a"; }
  return "$" + Number(v).toLocaleString(
    undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2}
  );
}
function pct(v, digits) {
  if (v === null || v === undefined || isNaN(v)) { return "n/a"; }
  return (Number(v) * 100).toFixed(digits === undefined ? 1 : digits) + "%";
}
function num(v, digits) {
  if (v === null || v === undefined || isNaN(v)) { return "n/a"; }
  return Number(v).toFixed(digits === undefined ? 4 : digits);
}
var GLYPH = {ok: "\u25CF", bad: "\u25A0", unknown: "\u25D0"};
function tabHtml(t) {
  var s = t.state || {word: "", level: "unknown"};
  return '<a class="tab' + (t.active ? " active" : "") + '" href="' + esc(t.href) + '" title="' +
    esc(t.title || "") + '"' + (t.active ? ' aria-current="page"' : "") + '><span class="eng">' +
    esc(t.label) + '</span><span class="tab-detail">' + esc(t.detail || "") +
    '</span><span class="tab-state ' + esc(s.level) + '">' + GLYPH[s.level] + " " + esc(s.word) +
    "</span></a>";
}
function renderTabs(data) {
  var html = (data.tabs || []).map(tabHtml).join("");
  if (data.finished_count) {
    html += '<a class="tab ghost' + (data.finished_active ? " active" : "") + '" href="?runs=1"' +
      (data.finished_active ? ' aria-current="page"' : "") + '><span class="tab-detail">Finished runs</span>' +
      '<span class="tab-state">' + esc(String(data.finished_count)) + " earlier</span></a>";
  }
  return html;
}
function renderRuns(data) {
  var rows = (data.runs || []).map(function (r) {
    return '<tr><td><a href="?run=' + encodeURIComponent(r.name) + '">' + esc(r.name) + "</a></td><td>" +
      esc(MARKETS[r.market] || r.market) + "</td><td>" + esc([r.strategy, r.interval].filter(Boolean).join(" \u00b7 ")) +
      '</td><td class="r">' + esc(r.equity === null ? "n/a" : money(r.equity)) + "</td></tr>";
  }).join("");
  return '<section class="panel"><div class="panel-head"><h2>Finished runs</h2></div><div class="table-wrap"><table>' +
    '<thead><tr><th>Run</th><th>Market</th><th>Strategy</th><th class="r">Last equity</th></tr></thead><tbody>' +
    rows + "</tbody></table></div></section>";
}
var MARKETS = {crypto: "Crypto", us_equity: "US equity"};
function renderApp(data) {
  var state = data.state;
  var out = "";
  if (data.view === "runs") {
    out = renderRuns(data);
  } else if (!state) {
    out += '<section class="panel"><p class="muted">Waiting for the first completed bar.</p></section>';
  } else {
    out += (data.finished ? "" : renderLamps(data)) + renderOverview(data);
    out += '<div class="pair">' + renderHoldings(data) + renderSlippage(data) + "</div>";
  }
  if (data.view !== "runs") { out += renderFills(data) + renderDecisions(data); }
  document.getElementById("app").innerHTML = out;
  document.getElementById("tabs").innerHTML = renderTabs(data);
}
function showConnLost() {
  document.getElementById("conn-banner").innerHTML =
    '<div class="conn-banner">Lost contact with the dashboard server ' +
    "&mdash; retrying&hellip;</div>";
}
function clearConnBanner() {
  document.getElementById("conn-banner").innerHTML = "";
}
var lastKey = null;
function poll() {
  fetch("/api/live" + window.location.search)
    .then(function (r) {
      if (!r.ok) { throw new Error("bad status " + r.status); }
      return r.json();
    })
    .then(function (data) {
      clearConnBanner();
      // Re-rendering rebuilds the DOM, which would close an open popover every poll.
      var key = JSON.stringify(data);
      if (key === lastKey) { return; }
      lastKey = key;
      renderApp(data);
    })
    .catch(function () { showConnLost(); });
}
(function () {
  var el = document.getElementById("live-data");
  var initial = null;
  try { initial = JSON.parse(el.textContent); } catch (e) { initial = null; }
  if (initial) { lastKey = JSON.stringify(initial); renderApp(initial); }
  setInterval(poll, POLL_INTERVAL_MS);
})();
"""
    )


def render_live_html(payload: dict[str, Any]) -> str:
    """Build the live-session HTML page for an initial ``payload`` snapshot.

    ``payload`` is whatever :func:`trading.dashboard.live_payload.build_live_payload`
    returns. The page embeds it for the first paint, then polls
    ``GET /api/live`` every :data:`POLL_INTERVAL_MS` and re-renders through the
    same JavaScript function — see the module docstring for why there is no
    no-JavaScript fallback here, unlike the finished-run static export.
    """
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Paper desk</title>
<link rel="icon" href="data:," />
<script>{HEAD_SCRIPT}</script>
{FONT_LINKS}
<style>{LIVE_STYLE}{INFO_CSS}{_TAB_CSS}{CHART_CSS}{PANELS_CSS}</style>
</head>
<body>
<div class="wrap">
<div class="topbar">
<h1 style="display:flex;align-items:center;gap:8px">Paper desk {_TITLE_INFO}</h1>
{theme_toggle_html()}
</div>
<div id="tabs" class="tabs"></div>
<div id="conn-banner"></div>
<div id="app">Loading&hellip;</div>
</div>
<script type="application/json" id="live-data">
{_embed_json(payload)}
</script>
<script>
{INFO_JS}
</script>
<script>
{CHART_JS}
{PANELS_JS}
</script>
<script>
{_render_script(POLL_INTERVAL_MS)}
</script>
<script>
{TOGGLE_SCRIPT}
</script>

</body>
</html>
"""
