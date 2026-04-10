#!/usr/bin/env python3
from __future__ import annotations

import argparse
import base64
import csv
import html
import json
from collections import defaultdict
from pathlib import Path
from string import Template


DEFAULT_CSV_PATH = "reporte_tickets_semanales.csv"
DEFAULT_OUTPUT_PATH = "reporte_tickets_graficos.html"
DEFAULT_LOGO_PATH = str(Path(__file__).resolve().parent / "assets" / "lau.png")
COLORS = [
    "#2563eb",
    "#059669",
    "#dc2626",
    "#7c3aed",
    "#ea580c",
    "#0891b2",
    "#be123c",
    "#4d7c0f",
    "#9333ea",
    "#0f766e",
]


def read_report(csv_path: Path) -> list[dict[str, str | int]]:
    rows: list[dict[str, str | int]] = []
    with csv_path.open(newline="", encoding="utf-8") as csv_file:
        reader = csv.DictReader(csv_file)
        for row in reader:
            rows.append(
                {
                    "anio": int(row["anio"]),
                    "semana": int(row["semana"]),
                    "inicio_semana": row["inicio_semana"],
                    "fin_semana": row["fin_semana"],
                    "analista_qa": row["analista_qa"],
                    "institucion": row.get("institucion", "Sin institucion"),
                    "cantidad_tickets": int(row["cantidad_tickets"]),
                }
            )
    return rows


def build_logo_markup(logo_path: Path | None) -> str:
    if logo_path is None or not logo_path.exists():
        return ""

    encoded_logo = base64.b64encode(logo_path.read_bytes()).decode("ascii")
    return (
        '<div class="hero-logo-wrap">'
        f'<img class="hero-logo" src="data:image/png;base64,{encoded_logo}" alt="Logo">'
        "</div>"
    )


def svg_bar_chart(
    title: str,
    data: list[tuple[str, int]],
    width: int = 1100,
    height: int = 420,
    color: str = "#2563eb",
) -> str:
    margin_left = 70
    margin_right = 24
    margin_top = 46
    margin_bottom = 92
    chart_width = width - margin_left - margin_right
    chart_height = height - margin_top - margin_bottom
    max_value = max((value for _, value in data), default=1)
    bar_gap = 8
    bar_width = max(12, (chart_width - bar_gap * max(len(data) - 1, 0)) / max(len(data), 1))

    bars = []
    labels = []
    for index, (label, value) in enumerate(data):
        x = margin_left + index * (bar_width + bar_gap)
        bar_height = chart_height * value / max_value if max_value else 0
        y = margin_top + chart_height - bar_height
        bars.append(
            f'<rect x="{x:.2f}" y="{y:.2f}" width="{bar_width:.2f}" '
            f'height="{bar_height:.2f}" fill="{color}" rx="4" />'
        )
        bars.append(
            f'<text x="{x + bar_width / 2:.2f}" y="{y - 7:.2f}" '
            f'text-anchor="middle" class="value">{value}</text>'
        )
        labels.append(
            f'<text x="{x + bar_width / 2:.2f}" y="{height - 64}" '
            f'text-anchor="end" transform="rotate(-45 {x + bar_width / 2:.2f},{height - 64})" '
            f'class="axis">{html.escape(label)}</text>'
        )

    y_lines = []
    for step in range(6):
        value = round(max_value * step / 5)
        y = margin_top + chart_height - (chart_height * step / 5)
        y_lines.append(
            f'<line x1="{margin_left}" y1="{y:.2f}" x2="{width - margin_right}" y2="{y:.2f}" '
            'stroke="#e5e7eb" />'
        )
        y_lines.append(
            f'<text x="{margin_left - 12}" y="{y + 4:.2f}" text-anchor="end" class="axis">{value}</text>'
        )

    return f"""
    <section>
      <h2>{html.escape(title)}</h2>
      <svg viewBox="0 0 {width} {height}" role="img" aria-label="{html.escape(title)}">
        <text x="{margin_left}" y="24" class="chart-title">{html.escape(title)}</text>
        {''.join(y_lines)}
        <line x1="{margin_left}" y1="{margin_top + chart_height}" x2="{width - margin_right}" y2="{margin_top + chart_height}" stroke="#111827" />
        {''.join(bars)}
        {''.join(labels)}
      </svg>
    </section>
    """


def build_heatmap(rows: list[dict[str, str | int]]) -> str:
    weeks = sorted({(row["anio"], row["semana"]) for row in rows})
    analysts = sorted({str(row["analista_qa"]) for row in rows})
    values = {
        (row["anio"], row["semana"], row["analista_qa"]): int(row["cantidad_tickets"])
        for row in rows
    }
    max_value = max(values.values(), default=1)

    header_cells = "".join(
        f"<th>{year}-S{week:02d}</th>" for year, week in weeks
    )
    body_rows = []
    for analyst in analysts:
        cells = []
        for year, week in weeks:
            value = values.get((year, week, analyst), 0)
            opacity = 0.08 + (0.82 * value / max_value if max_value else 0)
            cells.append(
                f'<td style="background: rgba(37, 99, 235, {opacity:.2f});">{value or ""}</td>'
            )
        body_rows.append(f"<tr><th>{html.escape(analyst)}</th>{''.join(cells)}</tr>")

    return f"""
    <section>
      <h2>Tickets por semana y analista</h2>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Analista QA</th>{header_cells}</tr></thead>
          <tbody>{''.join(body_rows)}</tbody>
        </table>
      </div>
    </section>
    """


def build_week_legend(rows: list[dict[str, str | int]]) -> str:
    week_ranges = {}
    for row in rows:
        key = (int(row["anio"]), int(row["semana"]))
        week_ranges[key] = (str(row["inicio_semana"]), str(row["fin_semana"]))

    legend_rows = []
    for year, week in sorted(week_ranges):
        start_date, end_date = week_ranges[(year, week)]
        legend_rows.append(
            "<tr>"
            f"<td>{year}-S{week:02d}</td>"
            f"<td>{html.escape(start_date)}</td>"
            f"<td>{html.escape(end_date)}</td>"
            "</tr>"
        )

    return f"""
    <section>
      <h2>Leyenda de semanas</h2>
      <div class="table-wrap">
        <table class="legend-table">
          <thead>
            <tr>
              <th>Semana</th>
              <th>Inicio</th>
              <th>Fin</th>
            </tr>
          </thead>
          <tbody>{''.join(legend_rows)}</tbody>
        </table>
      </div>
    </section>
    """


def build_html(rows: list[dict[str, str | int]], logo_path: Path | None) -> str:
    weekly_totals = defaultdict(int)
    analyst_totals = defaultdict(int)
    institution_totals = defaultdict(int)

    for row in rows:
        week_key = f"{row['anio']}-S{row['semana']:02d}"
        weekly_totals[week_key] += int(row["cantidad_tickets"])
        analyst_totals[str(row["analista_qa"])] += int(row["cantidad_tickets"])
        institution_totals[str(row["institucion"])] += int(row["cantidad_tickets"])

    weekly_data = sorted(weekly_totals.items())
    analyst_data = sorted(analyst_totals.items(), key=lambda item: (-item[1], item[0]))

    total_tickets = sum(value for _, value in weekly_data)
    total_weeks = len(weekly_data)
    total_analysts = len(analyst_data)
    total_institutions = len(institution_totals)
    logo_markup = build_logo_markup(logo_path)

    template = Template("""<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Dashboard de tickets QA</title>
  <style>
    :root {
      color: #111827;
      background: #eef2f7;
      font-family: Arial, Helvetica, sans-serif;
    }
    * {
      box-sizing: border-box;
    }
    body {
      margin: 0;
      padding: 28px;
    }
    main {
      max-width: 1180px;
      margin: 0 auto;
    }
    h1 {
      margin: 0 0 8px;
      font-size: 34px;
      letter-spacing: 0;
    }
    h2 {
      margin: 0 0 14px;
      font-size: 20px;
    }
    p {
      color: #4b5563;
      line-height: 1.5;
    }
    .hero {
      background: linear-gradient(135deg, #ffffff 0%, #e0f2fe 58%, #dcfce7 100%);
      border: 1px solid #dbeafe;
      border-radius: 8px;
      padding: 26px;
      box-shadow: 0 16px 42px rgba(15, 23, 42, 0.10);
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 24px;
    }
    .hero-content {
      min-width: 0;
    }
    .hero p {
      max-width: 760px;
      margin-bottom: 0;
    }
    .hero-logo-wrap {
      width: 130px;
      height: 130px;
      flex: 0 0 auto;
      display: flex;
      align-items: center;
      justify-content: center;
    }
    .hero-logo {
      width: 100%;
      height: 100%;
      object-fit: contain;
    }
    .summary {
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 14px;
      margin: 24px 0;
    }
    .institution-cards {
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 14px;
      margin: 18px 0 24px;
    }
    .institution-card {
      background: linear-gradient(135deg, #ffffff 0%, #f8fafc 100%);
      border: 1px solid #e5e7eb;
      border-left: 6px solid #2563eb;
      border-radius: 8px;
      padding: 18px;
      box-shadow: 0 8px 24px rgba(15, 23, 42, 0.06);
    }
    .institution-card span {
      display: block;
      color: #64748b;
      font-size: 13px;
      font-weight: 700;
      text-transform: uppercase;
    }
    .institution-card strong {
      display: block;
      margin-top: 8px;
      color: #111827;
      font-size: 30px;
    }
    .metric, section {
      background: #ffffff;
      border: 1px solid #e5e7eb;
      border-radius: 8px;
      padding: 18px;
      box-shadow: 0 8px 24px rgba(15, 23, 42, 0.06);
    }
    .metric span {
      display: block;
      color: #6b7280;
      font-size: 14px;
    }
    .metric strong {
      display: block;
      margin-top: 6px;
      font-size: 26px;
    }
    .metric:nth-child(1) strong {
      color: #2563eb;
    }
    .metric:nth-child(2) strong {
      color: #059669;
    }
    .metric:nth-child(3) strong {
      color: #dc2626;
    }
    .metric:nth-child(4) strong {
      color: #7c3aed;
    }
    section {
      margin: 18px 0;
      overflow: hidden;
    }
    .controls {
      display: grid;
      grid-template-columns: repeat(6, minmax(0, 1fr));
      gap: 12px;
    }
    label {
      display: block;
      color: #374151;
      font-size: 13px;
      font-weight: 700;
      margin-bottom: 6px;
    }
    select, input, button {
      width: 100%;
      min-height: 40px;
      border: 1px solid #cbd5e1;
      border-radius: 8px;
      background: #ffffff;
      color: #111827;
      font: inherit;
      padding: 8px 10px;
    }
    button {
      cursor: pointer;
      background: #2563eb;
      border-color: #2563eb;
      color: #ffffff;
      font-weight: 700;
    }
    button.secondary {
      background: #ffffff;
      color: #111827;
      border-color: #9ca3af;
    }
    .button-row {
      display: flex;
      gap: 10px;
      margin-top: 14px;
      flex-wrap: wrap;
    }
    .button-row button {
      width: auto;
    }
    .hint {
      margin: 10px 0 0;
      color: #6b7280;
      font-size: 13px;
    }
    svg {
      width: 100%;
      height: auto;
      display: block;
    }
    .chart-title {
      font-weight: 700;
      font-size: 16px;
      fill: #111827;
    }
    .axis, .value {
      font-size: 12px;
      fill: #374151;
    }
    .value {
      font-weight: 700;
    }
    .bar {
      cursor: pointer;
      transition: opacity 160ms ease;
    }
    .bar:hover {
      opacity: 0.82;
    }
    .chart-shell {
      background: linear-gradient(180deg, #ffffff 0%, #f8fafc 100%);
    }
    .table-wrap {
      overflow-x: auto;
    }
    table {
      border-collapse: collapse;
      min-width: 720px;
      width: 100%;
      font-size: 13px;
    }
    th, td {
      border: 1px solid #e5e7eb;
      padding: 8px;
      text-align: center;
      white-space: nowrap;
    }
    th {
      background: #f1f5f9;
      text-align: left;
    }
    td {
      font-weight: 700;
    }
    .legend-table {
      min-width: 420px;
      max-width: 680px;
    }
    .heatmap-cell {
      cursor: pointer;
    }
    .split {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 18px;
    }
    @media (max-width: 860px) {
      body {
        padding: 14px;
      }
      .summary, .institution-cards, .controls, .split {
        grid-template-columns: 1fr;
      }
      .hero {
        align-items: flex-start;
        flex-direction: column;
      }
      .hero-logo-wrap {
        width: 96px;
        height: 96px;
      }
      .button-row button {
        width: 100%;
      }
    }
  </style>
</head>
<body>
  <main>
    <div class="hero">
      <div class="hero-content">
        <h1>Dashboard de tickets QA</h1>
        <p>Explora tickets por semana, analista e institucion. Haz clic sobre barras o celdas para enfocar el reporte al instante.</p>
      </div>
      $logo_markup
    </div>
    <div class="institution-cards" id="institutionCards"></div>
    <div class="summary">
      <div class="metric"><span>Total tickets filtrados</span><strong id="metricTickets">$total_tickets</strong></div>
      <div class="metric"><span>Semanas visibles</span><strong id="metricWeeks">$total_weeks</strong></div>
      <div class="metric"><span>Analistas QA visibles</span><strong id="metricAnalysts">$total_analysts</strong></div>
      <div class="metric"><span>Instituciones visibles</span><strong id="metricInstitutions">$total_institutions</strong></div>
    </div>

    <section>
      <h2>Filtros</h2>
      <div class="controls">
        <div>
          <label for="analystFilter">Analista QA</label>
          <select id="analystFilter"></select>
        </div>
        <div>
          <label for="weekFilter">Semana</label>
          <select id="weekFilter"></select>
        </div>
        <div>
          <label for="monthFilter">Mes</label>
          <select id="monthFilter"></select>
        </div>
        <div>
          <label for="institutionFilter">Institucion</label>
          <select id="institutionFilter"></select>
        </div>
        <div>
          <label for="searchFilter">Buscar analista</label>
          <input id="searchFilter" type="search" placeholder="Ej. Alexander">
        </div>
        <div>
          <label for="chartMode">Vista del grafico</label>
          <select id="chartMode">
            <option value="week">Tickets por semana</option>
            <option value="analyst">Tickets por analista</option>
            <option value="institution">Tickets por institucion</option>
          </select>
        </div>
      </div>
      <div class="button-row">
        <button id="resetFilters" type="button">Limpiar filtros</button>
        <button class="secondary" id="toggleHeatmap" type="button">Mostrar u ocultar matriz</button>
      </div>
      <p class="hint" id="activeFilterText"></p>
    </section>

    <section class="chart-shell">
      <h2 id="chartTitle">Tickets por semana</h2>
      <div id="chart"></div>
      <p class="hint">Haz clic en una barra para aplicar ese filtro.</p>
    </section>

    <div class="split">
      <section>
        <h2>Ranking actual</h2>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Analista QA</th><th>Tickets</th></tr></thead>
            <tbody id="rankingBody"></tbody>
          </table>
        </div>
      </section>
      <section>
        <h2>Instituciones</h2>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Institucion</th><th>Tickets</th></tr></thead>
            <tbody id="institutionBody"></tbody>
          </table>
        </div>
      </section>
      <section>
        <h2>Leyenda de semanas</h2>
        <div class="table-wrap">
          <table class="legend-table">
            <thead><tr><th>Semana</th><th>Inicio</th><th>Fin</th></tr></thead>
            <tbody id="legendBody"></tbody>
          </table>
        </div>
      </section>
    </div>

    <section id="heatmapSection">
      <h2>Tickets por semana y analista</h2>
      <div class="table-wrap">
        <table>
          <thead id="heatmapHead"></thead>
          <tbody id="heatmapBody"></tbody>
        </table>
      </div>
    </section>
  </main>
  <script>
    const reportRows = $report_data;
    const colors = ["#2563eb", "#059669", "#dc2626", "#7c3aed", "#ea580c", "#0891b2"];
    const state = {
      analyst: "todos",
      week: "todas",
      month: "todos",
      institution: "todas",
      search: "",
      chartMode: "week",
      heatmapVisible: true
    };

    const analystFilter = document.getElementById("analystFilter");
    const weekFilter = document.getElementById("weekFilter");
    const monthFilter = document.getElementById("monthFilter");
    const institutionFilter = document.getElementById("institutionFilter");
    const searchFilter = document.getElementById("searchFilter");
    const chartMode = document.getElementById("chartMode");
    const chart = document.getElementById("chart");

    function weekKey(row) {
      return row.anio + "-S" + String(row.semana).padStart(2, "0");
    }

    function monthKey(row) {
      return String(row.inicio_semana).slice(0, 7);
    }

    function uniqueSorted(values) {
      return Array.from(new Set(values)).sort(function(a, b) {
        return String(a).localeCompare(String(b), "es");
      });
    }

    function sumBy(rows, keyFn) {
      const map = new Map();
      rows.forEach(function(row) {
        const key = keyFn(row);
        map.set(key, (map.get(key) || 0) + row.cantidad_tickets);
      });
      return Array.from(map.entries());
    }

    function filteredRows() {
      return reportRows.filter(function(row) {
        const analystMatch = state.analyst === "todos" || row.analista_qa === state.analyst;
        const weekMatch = state.week === "todas" || weekKey(row) === state.week;
        const monthMatch = state.month === "todos" || monthKey(row) === state.month;
        const institutionMatch = state.institution === "todas" || row.institucion === state.institution;
        const searchMatch = !state.search || row.analista_qa.toLowerCase().includes(state.search.toLowerCase());
        return analystMatch && weekMatch && monthMatch && institutionMatch && searchMatch;
      });
    }

    function populateFilters() {
      const analysts = uniqueSorted(reportRows.map(function(row) { return row.analista_qa; }));
      const weeks = uniqueSorted(reportRows.map(weekKey));
      const months = uniqueSorted(reportRows.map(monthKey));
      const institutions = uniqueSorted(reportRows.map(function(row) { return row.institucion; }));

      analystFilter.innerHTML = '<option value="todos">Todos</option>' + analysts.map(function(analyst) {
        return '<option value="' + escapeHtml(analyst) + '">' + escapeHtml(analyst) + '</option>';
      }).join("");

      weekFilter.innerHTML = '<option value="todas">Todas</option>' + weeks.map(function(week) {
        return '<option value="' + week + '">' + week + '</option>';
      }).join("");

      monthFilter.innerHTML = '<option value="todos">Todos</option>' + months.map(function(month) {
        return '<option value="' + month + '">' + month + '</option>';
      }).join("");

      institutionFilter.innerHTML = '<option value="todas">Todas</option>' + institutions.map(function(institution) {
        return '<option value="' + escapeHtml(institution) + '">' + escapeHtml(institution) + '</option>';
      }).join("");
    }

    function escapeHtml(value) {
      return String(value).replace(/[&<>"']/g, function(char) {
        return ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#039;" })[char];
      });
    }

    function renderMetrics(rows) {
      const total = rows.reduce(function(sum, row) { return sum + row.cantidad_tickets; }, 0);
      document.getElementById("metricTickets").textContent = total;
      document.getElementById("metricWeeks").textContent = new Set(rows.map(weekKey)).size;
      document.getElementById("metricAnalysts").textContent = new Set(rows.map(function(row) { return row.analista_qa; })).size;
      document.getElementById("metricInstitutions").textContent = new Set(rows.map(function(row) { return row.institucion; })).size;

      const filters = [];
      if (state.analyst !== "todos") filters.push("Analista: " + state.analyst);
      if (state.week !== "todas") filters.push("Semana: " + state.week);
      if (state.month !== "todos") filters.push("Mes: " + state.month);
      if (state.institution !== "todas") filters.push("Institucion: " + state.institution);
      if (state.search) filters.push("Busqueda: " + state.search);
      document.getElementById("activeFilterText").textContent = filters.length ? filters.join(" | ") : "Sin filtros activos.";
    }

    function renderInstitutionCards(rows) {
      const ranking = sumBy(rows, function(row) { return row.institucion; })
        .sort(function(a, b) { return b[1] - a[1] || a[0].localeCompare(b[0], "es"); });
      document.getElementById("institutionCards").innerHTML = ranking.map(function(item, index) {
        const color = colors[index % colors.length];
        return '<div class="institution-card" style="border-left-color: ' + color + ';">'
          + '<span>' + escapeHtml(item[0]) + '</span>'
          + '<strong>' + item[1] + '</strong>'
          + '</div>';
      }).join("") || '<div class="institution-card"><span>Sin datos</span><strong>0</strong></div>';
    }

    function renderChart(rows) {
      let data;
      let title;
      if (state.chartMode === "week") {
        data = sumBy(rows, weekKey).sort(function(a, b) { return a[0].localeCompare(b[0]); });
        title = "Tickets por semana";
      } else if (state.chartMode === "institution") {
        data = sumBy(rows, function(row) { return row.institucion; }).sort(function(a, b) { return b[1] - a[1] || a[0].localeCompare(b[0], "es"); });
        title = "Tickets por institucion";
      } else {
        data = sumBy(rows, function(row) { return row.analista_qa; }).sort(function(a, b) { return b[1] - a[1] || a[0].localeCompare(b[0], "es"); });
        title = "Tickets por analista QA";
      }

      document.getElementById("chartTitle").textContent = title;
      if (!data.length) {
        chart.innerHTML = "<p>No hay datos para los filtros actuales.</p>";
        return;
      }

      const width = 1100;
      const height = 430;
      const margin = { left: 70, right: 24, top: 34, bottom: 110 };
      const chartWidth = width - margin.left - margin.right;
      const chartHeight = height - margin.top - margin.bottom;
      const maxValue = Math.max.apply(null, data.map(function(item) { return item[1]; })) || 1;
      const gap = 8;
      const barWidth = Math.max(14, (chartWidth - gap * Math.max(data.length - 1, 0)) / Math.max(data.length, 1));
      const yLines = [];

      for (let step = 0; step <= 5; step += 1) {
        const value = Math.round(maxValue * step / 5);
        const y = margin.top + chartHeight - (chartHeight * step / 5);
        yLines.push('<line x1="' + margin.left + '" y1="' + y + '" x2="' + (width - margin.right) + '" y2="' + y + '" stroke="#e5e7eb"></line>');
        yLines.push('<text x="' + (margin.left - 12) + '" y="' + (y + 4) + '" text-anchor="end" class="axis">' + value + '</text>');
      }

      const bars = data.map(function(item, index) {
        const label = item[0];
        const value = item[1];
        const x = margin.left + index * (barWidth + gap);
        const barHeight = chartHeight * value / maxValue;
        const y = margin.top + chartHeight - barHeight;
        const color = colors[index % colors.length];
        let clickAttr = 'data-analyst="' + escapeHtml(label) + '"';
        if (state.chartMode === "week") {
          clickAttr = 'data-week="' + label + '"';
        } else if (state.chartMode === "institution") {
          clickAttr = 'data-institution="' + escapeHtml(label) + '"';
        }
        return '<rect class="bar" ' + clickAttr + ' x="' + x + '" y="' + y + '" width="' + barWidth + '" height="' + barHeight + '" fill="' + color + '" rx="4"></rect>'
          + '<text x="' + (x + barWidth / 2) + '" y="' + (y - 7) + '" text-anchor="middle" class="value">' + value + '</text>'
          + '<text x="' + (x + barWidth / 2) + '" y="' + (height - 72) + '" text-anchor="end" transform="rotate(-45 ' + (x + barWidth / 2) + ',' + (height - 72) + ')" class="axis">' + escapeHtml(label) + '</text>';
      });

      chart.innerHTML = '<svg viewBox="0 0 ' + width + ' ' + height + '" role="img" aria-label="Grafico interactivo">'
        + yLines.join("")
        + '<line x1="' + margin.left + '" y1="' + (margin.top + chartHeight) + '" x2="' + (width - margin.right) + '" y2="' + (margin.top + chartHeight) + '" stroke="#111827"></line>'
        + bars.join("")
        + '</svg>';

      chart.querySelectorAll(".bar").forEach(function(bar) {
        bar.addEventListener("click", function() {
          if (bar.dataset.week) {
            state.week = bar.dataset.week;
            weekFilter.value = state.week;
          }
          if (bar.dataset.analyst) {
            state.analyst = bar.dataset.analyst;
            analystFilter.value = state.analyst;
          }
          if (bar.dataset.institution) {
            state.institution = bar.dataset.institution;
            institutionFilter.value = state.institution;
          }
          render();
        });
      });
    }

    function renderRanking(rows) {
      const ranking = sumBy(rows, function(row) { return row.analista_qa; })
        .sort(function(a, b) { return b[1] - a[1] || a[0].localeCompare(b[0], "es"); });
      document.getElementById("rankingBody").innerHTML = ranking.map(function(item) {
        return '<tr><td>' + escapeHtml(item[0]) + '</td><td>' + item[1] + '</td></tr>';
      }).join("") || '<tr><td colspan="2">Sin datos</td></tr>';
    }

    function renderInstitutionRanking(rows) {
      const ranking = sumBy(rows, function(row) { return row.institucion; })
        .sort(function(a, b) { return b[1] - a[1] || a[0].localeCompare(b[0], "es"); });
      document.getElementById("institutionBody").innerHTML = ranking.map(function(item) {
        return '<tr><td>' + escapeHtml(item[0]) + '</td><td>' + item[1] + '</td></tr>';
      }).join("") || '<tr><td colspan="2">Sin datos</td></tr>';
    }

    function renderLegend() {
      const ranges = new Map();
      reportRows.forEach(function(row) {
        ranges.set(weekKey(row), [row.inicio_semana, row.fin_semana]);
      });
      document.getElementById("legendBody").innerHTML = Array.from(ranges.entries())
        .sort(function(a, b) { return a[0].localeCompare(b[0]); })
        .map(function(item) {
          return '<tr><td>' + item[0] + '</td><td>' + item[1][0] + '</td><td>' + item[1][1] + '</td></tr>';
        }).join("");
    }

    function renderHeatmap(rows) {
      const weeks = uniqueSorted(rows.map(weekKey));
      const analysts = uniqueSorted(rows.map(function(row) { return row.analista_qa; }));
      const values = new Map();
      let maxValue = 1;

      rows.forEach(function(row) {
        const key = row.analista_qa + "||" + weekKey(row);
        values.set(key, (values.get(key) || 0) + row.cantidad_tickets);
        maxValue = Math.max(maxValue, values.get(key));
      });

      document.getElementById("heatmapHead").innerHTML = '<tr><th>Analista QA</th>' + weeks.map(function(week) {
        return '<th>' + week + '</th>';
      }).join("") + '</tr>';

      document.getElementById("heatmapBody").innerHTML = analysts.map(function(analyst) {
        const cells = weeks.map(function(week) {
          const value = values.get(analyst + "||" + week) || 0;
          const opacity = 0.08 + (0.82 * value / maxValue);
          return '<td class="heatmap-cell" data-analyst="' + escapeHtml(analyst) + '" data-week="' + week + '" style="background: rgba(37, 99, 235, ' + opacity.toFixed(2) + ');">' + (value || "") + '</td>';
        }).join("");
        return '<tr><th>' + escapeHtml(analyst) + '</th>' + cells + '</tr>';
      }).join("") || '<tr><td>Sin datos</td></tr>';

      document.querySelectorAll(".heatmap-cell").forEach(function(cell) {
        cell.addEventListener("click", function() {
          state.analyst = cell.dataset.analyst;
          state.week = cell.dataset.week;
          analystFilter.value = state.analyst;
          weekFilter.value = state.week;
          render();
        });
      });
    }

    function render() {
      const rows = filteredRows();
      renderInstitutionCards(rows);
      renderMetrics(rows);
      renderChart(rows);
      renderRanking(rows);
      renderInstitutionRanking(rows);
      renderLegend();
      renderHeatmap(rows);
      document.getElementById("heatmapSection").style.display = state.heatmapVisible ? "block" : "none";
    }

    analystFilter.addEventListener("change", function() {
      state.analyst = analystFilter.value;
      render();
    });
    weekFilter.addEventListener("change", function() {
      state.week = weekFilter.value;
      render();
    });
    monthFilter.addEventListener("change", function() {
      state.month = monthFilter.value;
      render();
    });
    institutionFilter.addEventListener("change", function() {
      state.institution = institutionFilter.value;
      render();
    });
    searchFilter.addEventListener("input", function() {
      state.search = searchFilter.value.trim();
      render();
    });
    chartMode.addEventListener("change", function() {
      state.chartMode = chartMode.value;
      render();
    });
    document.getElementById("resetFilters").addEventListener("click", function() {
      state.analyst = "todos";
      state.week = "todas";
      state.month = "todos";
      state.institution = "todas";
      state.search = "";
      state.chartMode = "week";
      analystFilter.value = state.analyst;
      weekFilter.value = state.week;
      monthFilter.value = state.month;
      institutionFilter.value = state.institution;
      searchFilter.value = "";
      chartMode.value = state.chartMode;
      render();
    });
    document.getElementById("toggleHeatmap").addEventListener("click", function() {
      state.heatmapVisible = !state.heatmapVisible;
      render();
    });

    populateFilters();
    render();
  </script>
</body>
</html>
""")
    return template.substitute(
        report_data=json.dumps(rows, ensure_ascii=False),
        total_tickets=total_tickets,
        total_weeks=total_weeks,
        total_analysts=total_analysts,
        total_institutions=total_institutions,
        logo_markup=logo_markup,
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Genera graficos HTML a partir del reporte semanal de tickets."
    )
    parser.add_argument(
        "--csv",
        default=DEFAULT_CSV_PATH,
        help=f"CSV origen. Por defecto: {DEFAULT_CSV_PATH}",
    )
    parser.add_argument(
        "--salida",
        default=DEFAULT_OUTPUT_PATH,
        help=f"HTML de salida. Por defecto: {DEFAULT_OUTPUT_PATH}",
    )
    parser.add_argument(
        "--logo",
        default=DEFAULT_LOGO_PATH,
        help=f"Logo para la cabecera. Por defecto: {DEFAULT_LOGO_PATH}",
    )
    args = parser.parse_args()

    csv_path = Path(args.csv)
    output_path = Path(args.salida)
    logo_path = Path(args.logo) if args.logo else None

    if not csv_path.exists():
        print(f"Error: no existe el CSV: {csv_path}")
        return 1

    rows = read_report(csv_path)
    if not rows:
        print(f"Error: el CSV no tiene datos: {csv_path}")
        return 1

    output_path.write_text(build_html(rows, logo_path), encoding="utf-8")
    print(f"Graficos generados: {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
