"""A small web scraper for news pages and product listings.

Based on the original Web Scrapper by Sayed Mannan Ahmad.

Dependencies:
    pip install requests beautifulsoup4

Interactive usage:
    python WebScrapper.py

Non-interactive usage:
    python WebScrapper.py --url https://example.com --type news \
        --format csv --output news.csv
"""

import argparse
import csv
import json
import sys
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup


DEFAULT_TIMEOUT = 10
DATA_SCHEMAS = {
    "news": ["title", "summary"],
    "products": ["name", "price"],
}
OUTPUT_FORMATS = ("csv", "json")


def fetch_html(url, timeout=DEFAULT_TIMEOUT):
    """Fetch a web page and return its HTML content."""
    if not isinstance(url, str) or not url.strip():
        raise ValueError("URL must not be empty.")

    cleaned_url = url.strip()
    parsed_url = urlparse(cleaned_url)
    if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
        raise ValueError("URL must start with http:// or https://.")

    try:
        response = requests.get(
            cleaned_url,
            headers={"User-Agent": "Hacktoberfest2024-jh-WebScrapper/1.0"},
            timeout=timeout,
        )
        response.raise_for_status()
    except requests.RequestException as exc:
        raise RuntimeError(f"Failed to fetch page: {exc}") from exc

    return response.text


def _element_text(element):
    if element is None:
        return ""
    return element.get_text(" ", strip=True)


def parse_html(html, data_type):
    """Extract supported records from HTML."""
    if data_type not in DATA_SCHEMAS:
        supported = ", ".join(DATA_SCHEMAS)
        raise ValueError(f"Unsupported data type: {data_type}. Use {supported}.")

    soup = BeautifulSoup(html, "html.parser")
    data = []

    if data_type == "news":
        for article in soup.find_all("article"):
            title = _element_text(article.find("h2"))
            summary = _element_text(article.find("p"))
            if title and summary:
                data.append({"title": title, "summary": summary})
    else:
        for product in soup.find_all("div", class_="product"):
            name = _element_text(product.find("h2"))
            price = _element_text(product.find("span", class_="price"))
            if name and price:
                data.append({"name": name, "price": price})

    return data


def _csv_fieldnames(data):
    fieldnames = []
    for row in data:
        for key in row:
            if key not in fieldnames:
                fieldnames.append(key)
    return fieldnames


def save_to_csv(data, filename, fieldnames=None):
    """Save a list of dictionaries to a CSV file."""
    rows = list(data)
    if any(not isinstance(row, dict) for row in rows):
        raise TypeError("CSV data must be a list of dictionaries.")

    if fieldnames is None:
        resolved_fieldnames = _csv_fieldnames(rows)
    else:
        resolved_fieldnames = list(fieldnames)

    with open(filename, "w", newline="", encoding="utf-8") as output_file:
        if not resolved_fieldnames:
            return

        dict_writer = csv.DictWriter(
            output_file,
            fieldnames=resolved_fieldnames,
            restval="",
        )
        dict_writer.writeheader()
        dict_writer.writerows(rows)


def save_to_json(data, filename):
    """Save records to a JSON file."""
    with open(filename, "w", encoding="utf-8") as output_file:
        json.dump(data, output_file, ensure_ascii=False, indent=4)


def main(url, data_type, output_format, filename):
    """Fetch, parse, and save data."""
    data_type = data_type.strip().lower()
    output_format = output_format.strip().lower()

    if data_type not in DATA_SCHEMAS:
        supported = ", ".join(DATA_SCHEMAS)
        raise ValueError(f"Unsupported data type: {data_type}. Use {supported}.")
    if output_format not in OUTPUT_FORMATS:
        raise ValueError("Unsupported format. Use 'csv' or 'json'.")

    html = fetch_html(url)
    data = parse_html(html, data_type)

    if output_format == "csv":
        save_to_csv(data, filename, DATA_SCHEMAS[data_type])
    else:
        save_to_json(data, filename)

    return data


def build_parser():
    parser = argparse.ArgumentParser(
        description="Scrape news articles or product listings into CSV or JSON."
    )
    parser.add_argument("--url", help="Page URL to scrape")
    parser.add_argument(
        "--type",
        dest="data_type",
        choices=sorted(DATA_SCHEMAS),
        help="Type of data to scrape",
    )
    parser.add_argument(
        "--format",
        dest="output_format",
        choices=OUTPUT_FORMATS,
        help="Output file format",
    )
    parser.add_argument("--output", dest="filename", help="Output filename")
    return parser


def _prompt_for_settings():
    url = input("Enter the URL to scrape: ")
    data_type = input("Enter the type of data to scrape (news/products): ")
    output_format = input("Enter the output format (csv/json): ")
    filename = input("Enter the filename to save the data: ")
    return url, data_type, output_format, filename


def cli(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    values = (args.url, args.data_type, args.output_format, args.filename)

    if any(value is not None for value in values):
        if not all(value is not None for value in values):
            parser.error(
                "Provide all of --url, --type, --format, and --output, "
                "or run without arguments for interactive mode."
            )
        settings = values
    else:
        settings = _prompt_for_settings()

    try:
        data = main(*settings)
    except (RuntimeError, TypeError, ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(f"Saved {len(data)} record(s) to {settings[3]}.")
    return 0


if __name__ == "__main__":
    sys.exit(cli())
