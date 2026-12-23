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

from trading.dashboard.live_components import INFO_CSS, INFO_JS, info_html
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
function tile(label, value) {
  return '<div class="tile"><div class="tile-label">' + esc(label) +
    '</div><div class="tile-value">' + esc(value) + '</div></div>';
}
function renderPositions(positions) {
  var symbols = Object.keys(positions || {});
  if (symbols.length === 0) {
    return '<p class="muted">No open positions.</p>';
  }
  var rows = symbols.map(function (sym) {
    var pos = positions[sym] || {};
    return "<tr><td>" + esc(sym) + "</td><td>" + num(pos.qty, 6) + "</td><td>" +
      esc(money(pos.avg_price)) + "</td></tr>";
  }).join("");
  return '<div class="table-wrap"><table><thead><tr><th>Symbol</th><th>Qty</th>' +
    "<th>Avg price</th></tr></thead><tbody>" + rows + "</tbody></table></div>";
}
function renderChart(chart) {
  var points = chart && chart.equity_points;
  if (!points) {
    return '<p class="muted">No completed bars yet.</p>';
  }
  var width = chart.width, height = chart.height;
  var marginLeft = 64, marginRight = 16, marginTop = 16, marginBottom = 28;
  var viewW = width + marginLeft + marginRight, viewH = height + marginTop + marginBottom;
  var svg = '<svg class="chart" viewBox="0 0 ' + viewW + " " + viewH +
    '" role="img" aria-label="Live equity curve" preserveAspectRatio="none">' +
    '<g transform="translate(' + marginLeft + "," + marginTop + ')">' +
    '<rect class="frame" x="0" y="0" width="' + width + '" height="' + height + '" />' +
    '<polyline class="equity" points="' + esc(points) + '" /></g>' +
    '<text class="axis" x="' + (marginLeft - 6) + '" y="' + (marginTop + 4) +
    '" text-anchor="end">' + esc(money(chart.y_max)) + "</text>" +
    '<text class="axis" x="' + (marginLeft - 6) + '" y="' + (marginTop + height) +
    '" text-anchor="end">' + esc(money(chart.y_min)) + "</text>";
  if (chart.start_ts) {
    svg += '<text class="axis" x="' + marginLeft + '" y="' + (marginTop + height + 18) +
      '" text-anchor="start">' + esc(chart.start_ts) + "</text>";
  }
  if (chart.end_ts) {
    svg += '<text class="axis" x="' + (marginLeft + width) + '" y="' + (marginTop + height + 18) +
      '" text-anchor="end">' + esc(chart.end_ts) + "</text>";
  }
  svg += "</svg>";
  return svg;
}
function renderDivergence(d) {
  if (!d) {
    return '<section class="panel"><h2>Fill divergence</h2>' +
      '<p class="muted">This session was not run with --divergence, so there is ' +
      "nothing to compare live fills against.</p></section>";
  }
  var tiles = tile("Rows", d.row_count) + tile("Paired fills", d.paired_count) +
    tile("Mean realized (bps)", num(d.mean_realized_slippage_bps, 2)) +
    tile("Mean modelled (bps)", num(d.mean_modelled_slippage_bps, 2)) +
    tile("Median realized (bps)", num(d.median_realized_slippage_bps, 2));
  var note = d.sufficient_sample
    ? ""
    : '<p class="warn">Below ' + d.min_paired_fills + " paired fills (" + d.paired_count +
      " so far) &mdash; not enough yet to say anything about the cost model.</p>";
  return '<section class="panel"><h2>Fill divergence</h2><div class="tiles">' + tiles +
    "</div>" + note + "</section>";
}
function renderLogTail(lines) {
  if (!lines || lines.length === 0) {
    return '<p class="muted">No bars logged yet.</p>';
  }
  return '<pre class="log">' + esc(lines.join("\n")) + "</pre>";
}
var MARKET_NAMES = {crypto: "Crypto", us_equity: "US equity"};
function sessionState(data) {
  var st = data.state;
  if (!st) { return {glyph: "◐", word: "Waiting", cls: "wait"}; }
  if (st.halted) { return {glyph: "■", word: "Halted", cls: "bad"}; }
  return {glyph: "●", word: "Running", cls: "ok"};
}
function renderTabs(data) {
  var meta = data.meta || {};
  var s = sessionState(data);
  var name = MARKET_NAMES[meta.market] || meta.market || "Session";
  var detail = [meta.strategy, meta.interval].filter(Boolean).join(" · ");
  var runTip = data.out_dir
    ? labelTip(detail || "run folder", "Run folder: " + data.out_dir)
    : esc(detail);
  return '<div class="tab active" aria-current="true"><span class="eng">Ch 1 · ' +
    esc(name) + '</span><span class="tab-detail">' + runTip + '</span><span class="tab-state ' +
    s.cls + '">' + s.glyph + " " + s.word + "</span></div>";
}
function renderApp(data) {
  var state = data.state;
  var out = "";
  if (!state) {
    out += '<section class="panel"><p class="muted">Waiting for the session&#39;s first ' +
      "completed bar (paper_state.json has not been written yet).</p></section>";
  } else {
    var badge = state.halted
      ? '<span class="badge halted">HALTED</span>'
      : '<span class="badge ok">RUNNING</span>';
    out += '<section class="panel"><div class="facts">' +
      '<div class="fact"><span class="fact-label">Status</span><span class="fact-value">' +
      badge + "</span></div>" +
      '<div class="fact"><span class="fact-label">As of</span><span class="fact-value">' +
      esc(state.ts) + "</span></div>" +
      '<div class="fact"><span class="fact-label">Equity</span><span class="fact-value">' +
      esc(money(state.equity)) + "</span></div>" +
      '<div class="fact"><span class="fact-label">Exposure</span><span class="fact-value">' +
      esc(pct(state.exposure)) + "</span></div>" +
      '<div class="fact"><span class="fact-label">Cash</span><span class="fact-value">' +
      esc(money(state.cash)) + "</span></div>" +
      "</div></section>";
    out += '<section class="panel"><h2>Positions</h2>' +
      renderPositions(state.positions) + "</section>";
  }
  out += '<section class="panel"><h2>Equity curve</h2>' +
    renderChart(data.chart) + "</section>";
  out += '<section class="panel"><h2>Recent bars</h2>' +
    renderLogTail(data.log_tail) + "</section>";
  out += renderDivergence(data.divergence);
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
  fetch("/api/live")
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
<title>Live paper session dashboard</title>
<script>{HEAD_SCRIPT}</script>
{FONT_LINKS}
<style>{LIVE_STYLE}{INFO_CSS}{_TAB_CSS}</style>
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
{_render_script(POLL_INTERVAL_MS)}
</script>
<script>
{TOGGLE_SCRIPT}
</script>

</body>
</html>
"""
