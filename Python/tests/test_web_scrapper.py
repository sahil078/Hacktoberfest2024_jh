import csv
import importlib.util
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock


HAS_DEPENDENCIES = (
    importlib.util.find_spec("requests") is not None
    and importlib.util.find_spec("bs4") is not None
)


@unittest.skipUnless(
    HAS_DEPENDENCIES,
    "WebScrapper tests require requests and beautifulsoup4.",
)
class WebScrapperTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        module_path = Path(__file__).resolve().parents[1] / "WebScrapper.py"
        spec = importlib.util.spec_from_file_location("web_scrapper", module_path)
        cls.web_scrapper = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = cls.web_scrapper
        spec.loader.exec_module(cls.web_scrapper)

    def test_save_to_csv_accepts_list_of_dictionaries(self):
        data = [
            {"title": "First", "summary": "Summary one"},
            {"title": "Second", "summary": "Summary two"},
        ]

        with tempfile.TemporaryDirectory() as temp_dir:
            output_path = Path(temp_dir) / "news.csv"
            self.web_scrapper.save_to_csv(data, output_path)

            with output_path.open(encoding="utf-8", newline="") as csv_file:
                reader = csv.DictReader(csv_file)
                self.assertEqual(reader.fieldnames, ["title", "summary"])
                self.assertEqual(list(reader), data)

    def test_save_to_csv_writes_header_for_empty_data_with_schema(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            output_path = Path(temp_dir) / "news.csv"
            self.web_scrapper.save_to_csv(
                [],
                output_path,
                fieldnames=["title", "summary"],
            )

            with output_path.open(encoding="utf-8", newline="") as csv_file:
                reader = csv.DictReader(csv_file)
                self.assertEqual(reader.fieldnames, ["title", "summary"])
                self.assertEqual(list(reader), [])

    def test_parse_html_skips_incomplete_news_articles(self):
        html = """
        <article><h2> Complete story </h2><p> A useful summary. </p></article>
        <article><h2> Missing summary</h2></article>
        <article><p>Missing title</p></article>
        """

        result = self.web_scrapper.parse_html(html, "news")

        self.assertEqual(
            result,
            [{"title": "Complete story", "summary": "A useful summary."}],
        )

    def test_parse_html_extracts_products(self):
        html = """
        <div class="product featured">
            <h2> Notebook </h2>
            <span class="price"> $5.00 </span>
        </div>
        <div class="product"><h2>Missing price</h2></div>
        """

        result = self.web_scrapper.parse_html(html, "products")

        self.assertEqual(
            result,
            [{"name": "Notebook", "price": "$5.00"}],
        )

    def test_parse_html_rejects_unknown_data_type(self):
        with self.assertRaisesRegex(ValueError, "Unsupported data type"):
            self.web_scrapper.parse_html("<html></html>", "unknown")

    def test_fetch_html_uses_timeout_and_returns_text(self):
        response = mock.Mock()
        response.text = "<html><body>OK</body></html>"

        with mock.patch.object(
            self.web_scrapper.requests,
            "get",
            return_value=response,
        ) as get:
            result = self.web_scrapper.fetch_html("https://example.com", timeout=5)

        self.assertEqual(result, response.text)
        response.raise_for_status.assert_called_once_with()
        get.assert_called_once_with(
            "https://example.com",
            headers={"User-Agent": "Hacktoberfest2024-jh-WebScrapper/1.0"},
            timeout=5,
        )

    def test_fetch_html_rejects_invalid_url(self):
        for invalid_url in ("", "example.com", "ftp://example.com"):
            with self.subTest(url=invalid_url):
                with self.assertRaisesRegex(ValueError, "URL must"):
                    self.web_scrapper.fetch_html(invalid_url)

    def test_main_exports_news_to_csv(self):
        html = (
            "<article><h2>Headline</h2>"
            "<p>Summary text</p></article>"
        )

        with tempfile.TemporaryDirectory() as temp_dir:
            output_path = Path(temp_dir) / "news.csv"
            with mock.patch.object(
                self.web_scrapper,
                "fetch_html",
                return_value=html,
            ):
                result = self.web_scrapper.main(
                    "https://example.com",
                    "news",
                    "csv",
                    output_path,
                )

            with output_path.open(encoding="utf-8", newline="") as csv_file:
                rows = list(csv.DictReader(csv_file))

        self.assertEqual(
            result,
            [{"title": "Headline", "summary": "Summary text"}],
        )
        self.assertEqual(
            rows,
            [{"title": "Headline", "summary": "Summary text"}],
        )

    def test_cli_accepts_non_interactive_options(self):
        output = io.StringIO()

        with mock.patch.object(
            self.web_scrapper,
            "main",
            return_value=[{"title": "Headline"}],
        ) as scrape, redirect_stdout(output):
            exit_code = self.web_scrapper.cli(
                [
                    "--url",
                    "https://example.com",
                    "--type",
                    "news",
                    "--format",
                    "csv",
                    "--output",
                    "news.csv",
                ]
            )

        self.assertEqual(exit_code, 0)
        scrape.assert_called_once_with(
            "https://example.com",
            "news",
            "csv",
            "news.csv",
        )
        self.assertEqual(output.getvalue(), "Saved 1 record(s) to news.csv.\n")

    def test_cli_requires_all_non_interactive_options(self):
        with mock.patch("sys.stderr", io.StringIO()):
            with self.assertRaises(SystemExit) as raised:
                self.web_scrapper.cli(["--url", "https://example.com"])

        self.assertEqual(raised.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
