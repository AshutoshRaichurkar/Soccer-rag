"""Download the papers listed in data/papers.yaml from arXiv into data/raw/.

For each paper we save two files:
    data/raw/<id>.pdf   - the paper itself
    data/raw/<id>.json  - title, authors, date, links (used later for citations)

Safe to run many times: papers that already exist are skipped.
"""

import json
import logging
import time
import urllib.request
from pathlib import Path

import arxiv
import yaml

logger = logging.getLogger(__name__)

# download.py lives in src/soccer_rag/ingestion/, so the repo root is 3 levels up
PROJECT_ROOT = Path(__file__).resolve().parents[3]
PAPERS_FILE = PROJECT_ROOT / "src" / "config" / "papers.yaml"   # was data/papers.yaml
RAW_DIR = PROJECT_ROOT / "data" / "raw"

PAUSE_SECONDS = 3  # arXiv asks for a pause between requests
USER_AGENT = "soccer-rag/0.1 (portfolio project)"


def load_paper_ids(papers_file: Path) -> list[str]:
    """Read the list of arXiv IDs from the YAML file."""
    with open(papers_file, encoding="utf-8") as f:
        config = yaml.safe_load(f)

    paper_ids = []
    for entry in config["papers"]:
        paper_ids.append(str(entry["id"]))
    return paper_ids


def fetch_metadata(client: arxiv.Client, paper_id: str) -> arxiv.Result:
    """Ask the arXiv API for one paper's details."""
    search = arxiv.Search(id_list=[paper_id])
    results = list(client.results(search))
    if not results:
        raise ValueError(f"No paper found on arXiv for id {paper_id}")
    return results[0]


def save_metadata(result: arxiv.Result, paper_id: str, json_path: Path) -> None:
    """Write the paper's details to a JSON file next to the PDF."""
    authors = []
    for author in result.authors:
        authors.append(author.name)

    metadata = {
        "arxiv_id": paper_id,
        "version_id": result.get_short_id(),  # e.g. 1802.07127v2
        "title": result.title,
        "authors": authors,
        "published": result.published.date().isoformat(),
        "categories": result.categories,
        "abstract": result.summary,
        "abs_url": result.entry_id,
        "pdf_url": result.pdf_url,
    }
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2, ensure_ascii=False)


def download_pdf(pdf_url: str, pdf_path: Path) -> None:
    """Download the PDF file. We write to a temp file first, so a failed
    download never leaves a half-written PDF behind."""
    request = urllib.request.Request(pdf_url, headers={"User-Agent": USER_AGENT})
    tmp_path = pdf_path.with_suffix(".pdf.part")
    with urllib.request.urlopen(request, timeout=60) as response:
        tmp_path.write_bytes(response.read())
    tmp_path.rename(pdf_path)


def download_paper(client: arxiv.Client, paper_id: str, out_dir: Path) -> bool:
    """Download one paper. Returns True if downloaded, False if it already existed."""
    pdf_path = out_dir / f"{paper_id}.pdf"
    json_path = out_dir / f"{paper_id}.json"

    if pdf_path.exists() and json_path.exists():
        logger.info("%s already exists, skipping", paper_id)
        return False

    result = fetch_metadata(client, paper_id)
    if result.pdf_url is None:
        raise ValueError(f"Paper {paper_id} has no PDF link")

    download_pdf(result.pdf_url, pdf_path)
    save_metadata(result, paper_id, json_path)
    logger.info("Downloaded %s: %s", paper_id, result.title)
    return True


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    paper_ids = load_paper_ids(PAPERS_FILE)
    client = arxiv.Client(delay_seconds=PAUSE_SECONDS, num_retries=3)

    downloaded = 0
    skipped = 0
    failed = []

    for paper_id in paper_ids:
        try:
            was_downloaded = download_paper(client, paper_id, RAW_DIR)
        except Exception as error:  # one bad paper shouldn't stop the rest
            logger.error("Failed %s: %s", paper_id, error)
            failed.append(paper_id)
            continue

        if was_downloaded:
            downloaded += 1
            time.sleep(PAUSE_SECONDS)
        else:
            skipped += 1

    logger.info("Done: %d downloaded, %d skipped, %d failed", downloaded, skipped, len(failed))
    if failed:
        logger.info("Failed IDs: %s", ", ".join(failed))


if __name__ == "__main__":
    main()