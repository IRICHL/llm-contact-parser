import json
from pathlib import Path

from openpyxl import Workbook

from .models import ContactInfo, ParseResult


def excel_value(value):
    if isinstance(value, list):
        value = ", ".join(value)
    # Website and model output are untrusted spreadsheet data.
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def export_results(results: list[ParseResult], output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    (output / "contacts.json").write_text(
        json.dumps([r.model_dump() for r in results], ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    book = Workbook()
    sheet = book.active
    sheet.title = "Contacts"
    fields = list(ContactInfo.model_fields)
    headers = ["url", "contact_page_url", *fields, "error", "warning"]
    sheet.append(headers)
    for item in results:
        contact = item.result.model_dump() if item.result else {}
        row = [item.url, item.contact_page_url, *(contact.get(f) for f in fields), item.error, item.warning]
        sheet.append([excel_value(v) for v in row])
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    book.save(output / "contacts.xlsx")
