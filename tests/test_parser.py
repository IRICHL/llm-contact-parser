import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from openpyxl import load_workbook

from contact_parser.__main__ import read_urls
from contact_parser.agent import ContactParser, parse_many
from contact_parser.browser import BrowserFetcher
from contact_parser.demo import CONTACT_URL, SOURCE_URL, DemoModel, demo_fetch
from contact_parser.export import export_results
from contact_parser.html import chosen_contact_url, contact_links, page_text
from contact_parser.models import ContactInfo, ParseResult


class HtmlTests(unittest.TestCase):
    def test_links_keep_case_deduplicate_and_exclude_other_origins(self):
        links = contact_links('''<a href="/Contacts#info">Контакты</a>
            <a href="/Contacts">Повтор</a><a href="https://other.example/">Other</a>
            <a href="javascript:alert(1)">No</a>''', SOURCE_URL)
        self.assertEqual(links, [{"url": CONTACT_URL, "text": "Контакты"}])
        self.assertEqual(chosen_contact_url("/Contacts", links, SOURCE_URL), CONTACT_URL)
        self.assertIsNone(chosen_contact_url("https://other.example/", links, SOURCE_URL))
        self.assertIsNone(chosen_contact_url("/invented", links, SOURCE_URL))

    def test_clean_text_removes_scripts_and_limits_context(self):
        text = page_text("<script>secret()</script><p>Hello</p><style>p{}</style>", 4)
        self.assertEqual(text, "Hell")

    def test_input_comments_deduplication_and_invalid_url(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "urls.txt"
            path.write_text(f"# example\n{SOURCE_URL}\n{SOURCE_URL}\n", encoding="utf-8")
            self.assertEqual(read_urls(path), [SOURCE_URL])
            path.write_text("file:///etc/passwd", encoding="utf-8")
            with self.assertRaises(ValueError):
                read_urls(path)

    def test_excel_preserves_results_and_neutralizes_formula_cells(self):
        results = [ParseResult(url=SOURCE_URL, result=ContactInfo(full_name="=1+1")),
                   ParseResult(url="https://failed.example/", error="Parsing failed: TimeoutError")]
        with tempfile.TemporaryDirectory() as temp:
            export_results(results, Path(temp))
            data = json.loads((Path(temp) / "contacts.json").read_text())
            self.assertEqual(data[0]["result"]["full_name"], "=1+1")
            book = load_workbook(Path(temp) / "contacts.xlsx")
            rows = list(book.active.values)
            column = rows[0].index("full_name")
            self.assertEqual(rows[1][column], "'=1+1")
            self.assertIn("TimeoutError", rows[2][rows[0].index("error")])
            book.close()


class WorkflowTests(unittest.IsolatedAsyncioTestCase):
    async def test_complete_graph_uses_contact_page(self):
        seen = []

        async def fetch(url):
            seen.append(url)
            return await demo_fetch(url)

        result = await ContactParser(DemoModel(), fetch).parse(SOURCE_URL)
        self.assertEqual(seen, [SOURCE_URL, CONTACT_URL])
        self.assertEqual(result.result.emails, ["hello@company.example"])
        self.assertEqual(result.contact_page_url, CONTACT_URL)
        self.assertIsNone(result.result.inn)

    async def test_model_invalid_json_is_a_failure_not_empty_success(self):
        class InvalidModel:
            async def ainvoke(self, messages):
                return SimpleNamespace(content="none" if messages[0][1].startswith("Choose") else "not JSON")

        results = await parse_many(ContactParser(InvalidModel(), demo_fetch), [SOURCE_URL])
        self.assertIsNone(results[0].result)
        self.assertIn("ValidationError", results[0].error)

    async def test_contact_fetch_failure_falls_back_and_records_warning(self):
        async def fetch(url):
            if url == CONTACT_URL:
                raise TimeoutError()
            return await demo_fetch(url)

        result = await ContactParser(DemoModel(), fetch).parse(SOURCE_URL)
        self.assertIsNotNone(result.result)
        self.assertIn("TimeoutError", result.warning)

    async def test_model_timeout_and_another_url_continues(self):
        class SlowModel:
            async def ainvoke(self, messages):
                await asyncio.sleep(1)

        results = await parse_many(ContactParser(SlowModel(), demo_fetch, timeout=0.01),
                                   [SOURCE_URL, "https://missing.example/"])
        self.assertIn("TimeoutError", results[0].error)
        self.assertIn("ValueError", results[1].error)

    async def test_concurrency_is_bounded_and_input_order_is_preserved(self):
        active = 0
        maximum = 0

        class Parser:
            async def parse(self, url):
                nonlocal active, maximum
                active += 1
                maximum = max(maximum, active)
                await asyncio.sleep(0.01)
                active -= 1
                return ParseResult(url=url, result=ContactInfo())

        urls = [f"https://site{i}.example/" for i in range(5)]
        results = await parse_many(Parser(), urls, concurrency=2)
        self.assertEqual(maximum, 2)
        self.assertEqual([r.url for r in results], urls)

    async def test_browser_page_is_closed_when_navigation_fails(self):
        class Page:
            closed = False

            async def goto(self, *args, **kwargs):
                raise TimeoutError()

            async def close(self):
                self.closed = True

        page = Page()

        class Browser:
            async def new_page(self):
                return page

        with self.assertRaises(TimeoutError):
            await BrowserFetcher(Browser())(SOURCE_URL)
        self.assertTrue(page.closed)
