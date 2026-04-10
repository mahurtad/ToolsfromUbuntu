#!/usr/bin/env python3
from __future__ import annotations

import argparse
import html
import mimetypes
import re
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

from generar_graficos_tickets import DEFAULT_LOGO_PATH, build_html, read_report
from reporte_tickets_semanales import SHEET_NAME, build_report, write_csv


BASE_DIR = Path(__file__).resolve().parent
GENERATED_DIR = BASE_DIR / "reportes_generados"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8020


def safe_filename(filename: str) -> str:
    clean_name = Path(filename).name
    clean_name = re.sub(r"[^A-Za-z0-9._ -]+", "_", clean_name).strip()
    return clean_name or "excel_origen.xlsx"


def parse_multipart_file(body: bytes, content_type: str, field_name: str) -> tuple[str, bytes]:
    boundary_match = re.search(r"boundary=(?P<boundary>[^;]+)", content_type)
    if not boundary_match:
        raise ValueError("No se encontro el boundary del formulario.")

    boundary = boundary_match.group("boundary").strip().strip('"').encode()
    parts = body.split(b"--" + boundary)

    for part in parts:
        part = part.strip(b"\r\n")
        if not part or part == b"--":
            continue

        header_blob, _, file_content = part.partition(b"\r\n\r\n")
        if not file_content:
            continue

        headers = header_blob.decode("utf-8", errors="replace")
        disposition_match = re.search(
            r'Content-Disposition: form-data;.*name="(?P<name>[^"]+)".*filename="(?P<filename>[^"]*)"',
            headers,
            re.IGNORECASE | re.DOTALL,
        )
        if not disposition_match or disposition_match.group("name") != field_name:
            continue

        filename = safe_filename(disposition_match.group("filename"))
        return filename, file_content.rstrip(b"\r\n")

    raise ValueError("No se encontro el archivo Excel en el formulario.")


def render_index() -> str:
    return """<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Indice de reportes</title>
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
      padding: 32px;
    }
    main {
      max-width: 1040px;
      margin: 0 auto;
    }
    header, section {
      background: #ffffff;
      border: 1px solid #e5e7eb;
      border-radius: 8px;
      box-shadow: 0 12px 28px rgba(15, 23, 42, 0.08);
      padding: 24px;
    }
    header {
      background: linear-gradient(135deg, #ffffff 0%, #e0f2fe 58%, #dcfce7 100%);
      margin-bottom: 18px;
    }
    h1, h2 {
      margin: 0 0 10px;
    }
    p {
      color: #4b5563;
      line-height: 1.5;
    }
    .table-wrap {
      overflow-x: auto;
      margin-top: 16px;
    }
    table {
      border-collapse: collapse;
      width: 100%;
      min-width: 780px;
      font-size: 14px;
    }
    th, td {
      border-bottom: 1px solid #e5e7eb;
      padding: 14px 12px;
      text-align: left;
      vertical-align: middle;
    }
    th {
      color: #475569;
      font-size: 12px;
      text-transform: uppercase;
      background: #f8fafc;
    }
    tr.report-row {
      cursor: pointer;
    }
    tr.report-row:hover {
      background: #f8fafc;
    }
    tr.report-row.selected {
      background: #eff6ff;
    }
    .status {
      display: inline-block;
      border-radius: 8px;
      background: #dcfce7;
      color: #166534;
      font-size: 12px;
      font-weight: 700;
      padding: 5px 9px;
    }
    .row-button {
      width: auto;
      min-height: 36px;
      margin: 0;
      padding: 8px 12px;
    }
    .report-panel {
      display: none;
      border: 1px solid #cbd5e1;
      border-left: 6px solid #2563eb;
      border-radius: 8px;
      padding: 18px;
      background: #f8fafc;
      margin-top: 18px;
    }
    .report-panel.open {
      display: block;
    }
    label {
      display: block;
      font-weight: 700;
      margin: 16px 0 6px;
    }
    input, button {
      width: 100%;
      min-height: 44px;
      border: 1px solid #cbd5e1;
      border-radius: 8px;
      background: #ffffff;
      color: #111827;
      font: inherit;
      padding: 10px;
    }
    button {
      cursor: pointer;
      margin-top: 16px;
      background: #2563eb;
      border-color: #2563eb;
      color: #ffffff;
      font-weight: 700;
    }
    .hint {
      font-size: 13px;
      color: #64748b;
    }
    @media (max-width: 760px) {
      body {
        padding: 16px;
      }
    }
  </style>
</head>
<body>
  <main>
    <header>
      <h1>Indice de reportes</h1>
      <p>Selecciona un reporte, sube el Excel origen y el servidor generara el CSV y el dashboard HTML automaticamente.</p>
    </header>

    <section>
      <h2>Reportes disponibles</h2>
      <div class="table-wrap">
        <table aria-label="Reportes disponibles">
          <thead>
            <tr>
              <th>Reporte</th>
              <th>Origen</th>
              <th>Salida</th>
              <th>Estado</th>
              <th>Accion</th>
            </tr>
          </thead>
          <tbody>
            <tr class="report-row" data-report="dashboard-qa">
              <td><strong>Dashboard de tickets QA</strong></td>
              <td>Excel con hoja Tickets Diarios</td>
              <td>CSV + Dashboard HTML</td>
              <td><span class="status">Disponible</span></td>
              <td><button class="row-button" type="button" data-report-button="dashboard-qa">Generar reporte</button></td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="report-panel" id="dashboard-qa-panel">
        <h3>Dashboard de tickets QA</h3>
        <p>Procesa la hoja Tickets Diarios, cuenta tickets por semana, analista QA e institucion, y genera el dashboard interactivo.</p>
        <form action="/generar-dashboard-qa" method="post" enctype="multipart/form-data">
          <label for="excel">Excel original</label>
          <input id="excel" name="excel" type="file" accept=".xlsx" required>
          <p class="hint">Usa el archivo Excel con la hoja Tickets Diarios.</p>
          <button type="submit">Generar reporte</button>
        </form>
      </div>
    </section>
  </main>
  <script>
    const rows = document.querySelectorAll(".report-row");
    const panel = document.getElementById("dashboard-qa-panel");

    function toggleReport(reportId) {
      const isOpen = panel.classList.contains("open");
      const selectedRow = Array.from(rows).find(function(row) {
        return row.dataset.report === reportId && row.classList.contains("selected");
      });
      const shouldClose = isOpen && selectedRow;

      rows.forEach(function(row) {
        row.classList.toggle("selected", !shouldClose && row.dataset.report === reportId);
      });
      panel.classList.toggle("open", !shouldClose);

      if (!shouldClose) {
        panel.scrollIntoView({ behavior: "smooth", block: "nearest" });
      }
    }

    rows.forEach(function(row) {
      row.addEventListener("click", function() {
        toggleReport(row.dataset.report);
      });
    });

    document.querySelectorAll("[data-report-button]").forEach(function(button) {
      button.addEventListener("click", function(event) {
        event.stopPropagation();
        toggleReport(button.dataset.reportButton);
      });
    });
  </script>
</body>
</html>
"""


def render_result(title: str, message: str, dashboard_url: str | None = None, csv_url: str | None = None) -> str:
    links = ""
    if dashboard_url and csv_url:
        links = (
            f'<p><a href="{html.escape(dashboard_url)}" target="_blank">Abrir dashboard</a></p>'
            f'<p><a href="{html.escape(csv_url)}" target="_blank">Descargar CSV generado</a></p>'
        )

    return f"""<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(title)}</title>
  <style>
    :root {{
      color: #111827;
      background: #eef2f7;
      font-family: Arial, Helvetica, sans-serif;
    }}
    body {{
      margin: 0;
      padding: 32px;
    }}
    main {{
      max-width: 760px;
      margin: 0 auto;
      background: #ffffff;
      border: 1px solid #e5e7eb;
      border-radius: 8px;
      box-shadow: 0 12px 28px rgba(15, 23, 42, 0.08);
      padding: 24px;
    }}
    a {{
      color: #2563eb;
      font-weight: 700;
    }}
    pre {{
      white-space: pre-wrap;
      background: #f8fafc;
      border: 1px solid #e5e7eb;
      border-radius: 8px;
      padding: 12px;
    }}
  </style>
</head>
<body>
  <main>
    <h1>{html.escape(title)}</h1>
    <pre>{html.escape(message)}</pre>
    {links}
    <p><a href="/">Volver al indice</a></p>
  </main>
</body>
</html>
"""


def generate_dashboard(excel_bytes: bytes, original_filename: str) -> tuple[str, str, str]:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    job_dir = GENERATED_DIR / f"dashboard_tickets_qa_{timestamp}"
    job_dir.mkdir(parents=True, exist_ok=True)

    excel_path = job_dir / safe_filename(original_filename)
    csv_path = job_dir / "reporte_tickets_semanales.csv"
    dashboard_path = job_dir / "reporte_tickets_graficos.html"

    excel_path.write_bytes(excel_bytes)

    report, stats = build_report(excel_path, SHEET_NAME, count_duplicates=False)
    write_csv(report, csv_path)
    rows = read_report(csv_path)

    logo_path = Path(DEFAULT_LOGO_PATH)
    dashboard_path.write_text(
        build_html(rows, logo_path if logo_path.exists() else None),
        encoding="utf-8",
    )

    relative_dashboard = dashboard_path.relative_to(GENERATED_DIR)
    relative_csv = csv_path.relative_to(GENERATED_DIR)
    dashboard_url = f"/reportes/{relative_dashboard.as_posix()}"
    csv_url = f"/reportes/{relative_csv.as_posix()}"

    message = (
        f"Archivo recibido: {excel_path.name}\n"
        f"Filas leidas: {stats['filas_leidas']}\n"
        f"Filas reportadas: {stats['filas_reportadas']}\n"
        f"Filas omitidas por datos incompletos: {stats['filas_omitidas']}\n"
        f"Tickets duplicados omitidos: {stats['duplicados_omitidos']}\n"
        f"CSV generado: {csv_path}\n"
        f"Dashboard generado: {dashboard_path}"
    )
    return message, dashboard_url, csv_url


class ReportServer(BaseHTTPRequestHandler):
    server_version = "ReportServer/1.0"

    def send_html(self, html_text: str, status: int = 200) -> None:
        data = html_text.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        if self.path == "/":
            self.send_html(render_index())
            return

        if self.path.startswith("/reportes/"):
            self.serve_generated_file()
            return

        self.send_html(render_result("No encontrado", "Ruta no encontrada."), status=404)

    def do_POST(self) -> None:
        if self.path != "/generar-dashboard-qa":
            self.send_html(render_result("No encontrado", "Ruta no encontrada."), status=404)
            return

        try:
            content_length = int(self.headers.get("Content-Length", "0"))
            content_type = self.headers.get("Content-Type", "")
            body = self.rfile.read(content_length)
            filename, excel_bytes = parse_multipart_file(body, content_type, "excel")
            message, dashboard_url, csv_url = generate_dashboard(excel_bytes, filename)
            self.send_html(render_result("Reporte generado", message, dashboard_url, csv_url))
        except Exception as exc:
            self.send_html(render_result("Error al generar reporte", str(exc)), status=500)

    def serve_generated_file(self) -> None:
        relative_path = unquote(self.path.removeprefix("/reportes/"))
        file_path = (GENERATED_DIR / relative_path).resolve()

        try:
            file_path.relative_to(GENERATED_DIR.resolve())
        except ValueError:
            self.send_html(render_result("Acceso invalido", "Ruta de archivo invalida."), status=403)
            return

        if not file_path.is_file():
            self.send_html(render_result("No encontrado", "Archivo no encontrado."), status=404)
            return

        content_type = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
        data = file_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def main() -> int:
    parser = argparse.ArgumentParser(description="Servidor local para generar reportes.")
    parser.add_argument("--host", default=DEFAULT_HOST, help=f"Host. Por defecto: {DEFAULT_HOST}")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"Puerto. Por defecto: {DEFAULT_PORT}")
    args = parser.parse_args()

    GENERATED_DIR.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer((args.host, args.port), ReportServer)
    print(f"Servidor de reportes: http://{args.host}:{args.port}/")
    server.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
