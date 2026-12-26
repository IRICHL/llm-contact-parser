import argparse
import asyncio
from pathlib import Path

from .agent import ContactParser, parse_many
from .demo import DemoModel, SOURCE_URL, demo_fetch
from .export import export_results
from .html import validate_url


def read_urls(path: Path) -> list[str]:
    urls = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            url = validate_url(line)
            if url not in urls:
                urls.append(url)
    if not urls:
        raise ValueError("The input file contains no URLs")
    return urls


async def run(args) -> int:
    if args.demo:
        results = await parse_many(ContactParser(DemoModel(), demo_fetch), [SOURCE_URL])
    else:
        from langchain_ollama import ChatOllama
        from playwright.async_api import async_playwright
        from .browser import BrowserFetcher

        urls = read_urls(args.input)
        llm = ChatOllama(model=args.model, base_url=args.ollama_url, temperature=0)
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch(headless=True)
            try:
                parser = ContactParser(llm, BrowserFetcher(browser), timeout=args.model_timeout)
                results = await parse_many(parser, urls, args.concurrency)
            finally:
                await browser.close()
    export_results(results, args.output)
    failed = sum(r.error is not None for r in results)
    print(f"Processed: {len(results)}; failed: {failed}; output: {args.output}")
    if args.demo:
        print("Synthetic demo: fixed model replies, no external requests.")
    return 1 if failed else 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract website contact details with LangGraph and Ollama.")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--demo", action="store_true", help="Run synthetic fixtures without Ollama or Chromium")
    source.add_argument("--input", type=Path, help="UTF-8 file with one http(s) URL per line")
    parser.add_argument("--output", type=Path, default=Path("results"))
    parser.add_argument("--model", default="mistral")
    parser.add_argument("--ollama-url", default="http://localhost:11434")
    parser.add_argument("--concurrency", type=int, default=1)
    parser.add_argument("--model-timeout", type=float, default=120)
    args = parser.parse_args()
    if args.concurrency < 1 or args.model_timeout <= 0:
        parser.error("Concurrency and model timeout must be positive")
    try:
        code = asyncio.run(run(args))
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Input/configuration error: {exc}\n")
    raise SystemExit(code)


if __name__ == "__main__":
    main()
