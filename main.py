"""Entry point for the soccer-rag pipeline.

Usage:
    python main.py download     # fetch papers from arXiv into data/raw/
"""

import argparse

from codebase.ingestion import download


def run_download() -> None:
    download.main()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="soccer-rag pipeline")
    subcommands = parser.add_subparsers(dest="command", required=True)

    subcommands.add_parser("download", help="Download papers listed in src/config/papers.yaml")
    # Later: subcommands.add_parser("ingest", ...), "embed", "ask", ...

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "download":
        run_download()


if __name__ == "__main__":
    main()