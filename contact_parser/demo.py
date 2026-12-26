"""Synthetic model replies and HTML. No network and no claims about LLM quality."""
import json
from pathlib import Path
from types import SimpleNamespace

FIXTURES = Path(__file__).resolve().parent.parent / "examples" / "demo"
SOURCE_URL = "https://company.example/"
CONTACT_URL = "https://company.example/Contacts"


async def demo_fetch(url: str) -> str:
    files = {SOURCE_URL: "index.html", CONTACT_URL: "contacts.html"}
    if url not in files:
        raise ValueError("Unknown demo URL")
    return (FIXTURES / files[url]).read_text(encoding="utf-8")


class DemoModel:
    async def ainvoke(self, messages):
        if messages[0][1].startswith("Choose"):
            return SimpleNamespace(content=CONTACT_URL)
        return SimpleNamespace(content=json.dumps({
            "emails": ["hello@company.example"], "phones": [],
            "full_name": "Демонстрационная компания",
            "actual_address": "Вымышленный город, Примерная улица, 1",
        }, ensure_ascii=False))
