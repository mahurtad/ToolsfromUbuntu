#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import re
import unicodedata
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile


EXCEL_PATH = "/home/nicamis/Descargas/Gestión Demanda Certificaciones LIUv2.xlsx"
SHEET_NAME = "Tickets Diarios"
OUTPUT_PATH = "reporte_tickets_semanales.csv"
MAIN_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PACKAGE_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
NS = {"m": MAIN_NS, "r": REL_NS, "rel": PACKAGE_REL_NS}


def normalize_header(value: str) -> str:
    text = unicodedata.normalize("NFKD", value.strip())
    text = "".join(char for char in text if not unicodedata.combining(char))
    return re.sub(r"\s+", " ", text).upper()


def cell_column_index(cell_ref: str) -> int:
    letters = "".join(char for char in cell_ref if char.isalpha())
    index = 0
    for letter in letters:
        index = index * 26 + ord(letter.upper()) - 64
    return index


def load_shared_strings(workbook_zip: ZipFile) -> list[str]:
    try:
        root = ET.fromstring(workbook_zip.read("xl/sharedStrings.xml"))
    except KeyError:
        return []

    strings = []
    for shared_item in root.findall("m:si", NS):
        parts = [text.text or "" for text in shared_item.findall(".//m:t", NS)]
        strings.append("".join(parts))
    return strings


def get_cell_value(cell: ET.Element, shared_strings: list[str]) -> str:
    inline = cell.find("m:is", NS)
    if inline is not None:
        return "".join(text.text or "" for text in inline.findall(".//m:t", NS))

    value_element = cell.find("m:v", NS)
    if value_element is None:
        return ""

    raw_value = value_element.text or ""
    if cell.attrib.get("t") == "s":
        index = int(raw_value)
        return shared_strings[index] if 0 <= index < len(shared_strings) else raw_value
    return raw_value


def row_values(row: ET.Element, shared_strings: list[str]) -> dict[int, str]:
    values = {}
    for cell in row.findall("m:c", NS):
        ref = cell.attrib.get("r", "")
        values[cell_column_index(ref)] = get_cell_value(cell, shared_strings).strip()
    return values


def get_sheet_xml_path(workbook_zip: ZipFile, sheet_name: str) -> str:
    workbook = ET.fromstring(workbook_zip.read("xl/workbook.xml"))
    relationships = ET.fromstring(workbook_zip.read("xl/_rels/workbook.xml.rels"))
    relationship_targets = {
        item.attrib["Id"]: item.attrib["Target"]
        for item in relationships.findall("rel:Relationship", NS)
    }

    for sheet in workbook.findall("m:sheets/m:sheet", NS):
        if sheet.attrib.get("name") != sheet_name:
            continue

        relationship_id = sheet.attrib[f"{{{REL_NS}}}id"]
        target = relationship_targets[relationship_id].lstrip("/")
        if target.startswith("xl/"):
            return target
        return f"xl/{target}"

    raise ValueError(f"No se encontro la hoja: {sheet_name}")


def workbook_uses_1904_dates(workbook_zip: ZipFile) -> bool:
    workbook = ET.fromstring(workbook_zip.read("xl/workbook.xml"))
    workbook_pr = workbook.find("m:workbookPr", NS)
    return workbook_pr is not None and workbook_pr.attrib.get("date1904") == "1"


def parse_excel_date(value: str, uses_1904_dates: bool) -> date | None:
    if not value:
        return None

    try:
        serial = float(value)
        base_date = datetime(1904, 1, 1) if uses_1904_dates else datetime(1899, 12, 30)
        return (base_date + timedelta(days=int(serial))).date()
    except ValueError:
        pass

    for date_format in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d/%m/%y"):
        try:
            return datetime.strptime(value, date_format).date()
        except ValueError:
            continue

    return None


def find_columns(headers: dict[int, str]) -> dict[str, int]:
    wanted_headers = {
        "institucion": "INSTITUCION",
        "sctask": "SCTASK",
        "analista": "ANALISTA QA",
        "fecha": "FECHA ASIGNACION",
    }
    normalized_headers = {
        normalize_header(header): column for column, header in headers.items()
    }

    columns = {}
    missing = []
    for name, header in wanted_headers.items():
        column = normalized_headers.get(header)
        if column is None:
            missing.append(header)
        else:
            columns[name] = column

    if missing:
        raise ValueError(f"No se encontraron estas columnas: {', '.join(missing)}")

    return columns


def build_report(
    excel_path: Path, sheet_name: str, count_duplicates: bool
) -> tuple[list[dict[str, str | int]], dict[str, int]]:
    counter: Counter[tuple[int, int, str, str]] = Counter()
    seen_tickets: set[tuple[str, int, int, str, str]] = set()
    stats = {
        "filas_leidas": 0,
        "filas_reportadas": 0,
        "filas_omitidas": 0,
        "duplicados_omitidos": 0,
    }

    with ZipFile(excel_path) as workbook_zip:
        shared_strings = load_shared_strings(workbook_zip)
        uses_1904_dates = workbook_uses_1904_dates(workbook_zip)
        sheet_xml_path = get_sheet_xml_path(workbook_zip, sheet_name)
        sheet_root = ET.fromstring(workbook_zip.read(sheet_xml_path))
        rows = sheet_root.findall("m:sheetData/m:row", NS)

        if not rows:
            return [], stats

        headers = row_values(rows[0], shared_strings)
        columns = find_columns(headers)

        for row in rows[1:]:
            stats["filas_leidas"] += 1
            values = row_values(row, shared_strings)
            institution = values.get(columns["institucion"], "").strip()
            sctask = values.get(columns["sctask"], "").strip()
            analyst = values.get(columns["analista"], "").strip()
            assignment_date = parse_excel_date(
                values.get(columns["fecha"], "").strip(), uses_1904_dates
            )

            if not institution or not sctask or not analyst or assignment_date is None:
                stats["filas_omitidas"] += 1
                continue

            iso_year, iso_week, _ = assignment_date.isocalendar()
            unique_key = (sctask, iso_year, iso_week, analyst, institution)

            if not count_duplicates and unique_key in seen_tickets:
                stats["duplicados_omitidos"] += 1
                continue

            seen_tickets.add(unique_key)
            counter[(iso_year, iso_week, analyst, institution)] += 1
            stats["filas_reportadas"] += 1

    report = []
    for (iso_year, iso_week, analyst, institution), quantity in sorted(counter.items()):
        monday = date.fromisocalendar(iso_year, iso_week, 1)
        sunday = date.fromisocalendar(iso_year, iso_week, 7)
        report.append(
            {
                "anio": iso_year,
                "semana": iso_week,
                "inicio_semana": monday.isoformat(),
                "fin_semana": sunday.isoformat(),
                "analista_qa": analyst,
                "institucion": institution,
                "cantidad_tickets": quantity,
            }
        )

    return report, stats


def write_csv(report: list[dict[str, str | int]], output_path: Path) -> None:
    fieldnames = [
        "anio",
        "semana",
        "inicio_semana",
        "fin_semana",
        "analista_qa",
        "institucion",
        "cantidad_tickets",
    ]
    with output_path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(report)


def print_summary(report: list[dict[str, str | int]], stats: dict[str, int]) -> None:
    print("Resumen")
    print(f"Filas leidas: {stats['filas_leidas']}")
    print(f"Filas reportadas: {stats['filas_reportadas']}")
    print(f"Filas omitidas por datos incompletos: {stats['filas_omitidas']}")
    print(f"Tickets duplicados omitidos: {stats['duplicados_omitidos']}")
    print()
    print("Primeras filas del reporte:")

    for item in report[:20]:
        print(
            f"{item['anio']}-S{item['semana']:02d} | "
            f"{item['inicio_semana']} a {item['fin_semana']} | "
            f"{item['analista_qa']} | {item['institucion']}: {item['cantidad_tickets']}"
        )

    if len(report) > 20:
        print(f"... {len(report) - 20} filas adicionales en el CSV.")


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Genera un reporte semanal de tickets por ANALISTA QA usando "
            "SCTASK y FECHA ASIGNACION."
        )
    )
    parser.add_argument(
        "--excel",
        default=EXCEL_PATH,
        help=f"Archivo Excel origen. Por defecto: {EXCEL_PATH}",
    )
    parser.add_argument(
        "--hoja",
        default=SHEET_NAME,
        help=f"Hoja a leer. Por defecto: {SHEET_NAME}",
    )
    parser.add_argument(
        "--salida",
        default=OUTPUT_PATH,
        help=f"CSV de salida. Por defecto: {OUTPUT_PATH}",
    )
    parser.add_argument(
        "--contar-duplicados",
        action="store_true",
        help="Cuenta filas duplicadas de SCTASK. Por defecto se omiten duplicados por semana y analista.",
    )
    args = parser.parse_args()

    excel_path = Path(args.excel)
    output_path = Path(args.salida)

    if not excel_path.exists():
        print(f"Error: no existe el archivo Excel: {excel_path}")
        return 1

    report, stats = build_report(excel_path, args.hoja, args.contar_duplicados)
    write_csv(report, output_path)
    print_summary(report, stats)
    print()
    print(f"Reporte generado: {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
