"""Master script to run full Reel -> OpenAI -> Notion pipeline."""

from __future__ import annotations

import argparse
import json
import os
import sys

from src.notion_integration import NotionIntegration
from src.processor import ReelProcessor
from src.scraper import InstagramReelScraper

DEFAULT_PARENT_PAGE_ID = "311c221d-48c5-80f6-a5f0-d8d5d24541f1"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run full Instagram Reel scraping and Notion sync pipeline.",
    )
    parser.add_argument("reel_url", help="Instagram Reel URL")
    parser.add_argument(
        "--model",
        default="gpt-4o-mini",
        help="OpenAI model for extraction (default: gpt-4o-mini)",
    )
    parser.add_argument(
        "--database-id",
        default=os.getenv("NOTION_DATABASE_ID"),
        help="Optional Notion database ID for page upserts.",
    )
    parser.add_argument(
        "--parent-page-id",
        default=os.getenv("NOTION_PARENT_PAGE_ID", DEFAULT_PARENT_PAGE_ID),
        help=(
            "Notion parent page ID for appending bullets/sub-pages "
            f"(default: {DEFAULT_PARENT_PAGE_ID})"
        ),
    )
    parser.add_argument(
        "--child-mode",
        choices=["bulleted_list", "sub_page"],
        default=os.getenv("NOTION_CHILD_MODE", "bulleted_list"),
        help="How to add entries under a parent page (default: bulleted_list)",
    )
    parser.add_argument(
        "--sessionid",
        default=os.getenv("INSTAGRAM_SESSIONID"),
        help="Optional Instagram sessionid for authenticated scraping.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    try:
        scraper = InstagramReelScraper(session_cookie=args.sessionid)
        processor = ReelProcessor(model=args.model)

        if args.database_id:
            notion = NotionIntegration(database_id=args.database_id)
        else:
            notion = NotionIntegration(
                parent_page_id=args.parent_page_id,
                child_mode=args.child_mode,
            )

        print(f"[1/3] Scraping reel: {args.reel_url}")
        raw_data = scraper.fetch_reel(args.reel_url)

        print("[2/3] Processing text with OpenAI")
        processed = processor.process(raw_data)

        print("[3/3] Syncing entities to Notion")
        result = notion.upsert_reel(processed)

        entities = processed.fields.get("entities", [])
        print("\nPipeline complete.")
        print(f"Entities extracted: {len(entities)}")
        print(f"Notion sync success: {result.success}")
        print(json.dumps(result.response, indent=2))
        return 0
    except Exception as exc:
        print(f"Pipeline failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
