#!/usr/bin/env python3
"""
Twitter/X Follower Analyser
===========================

Usage examples:
  python main.py --username thinkisick --mode api
  python main.py --username thinkisick --mode browser --cookies cookies.json
  python main.py --username thinkisick --mode api --max-following 500 --output-dir results/
  python main.py --username thinkisick --mode api --no-ai   # skip OpenAI, use rule-based
"""

import argparse
import asyncio
import sys
from pathlib import Path
from datetime import datetime

from tqdm import tqdm

from analyzer.text_analyzer import analyze
from summarizer.ai_summarizer import Summarizer
from utils.output import save_json, save_report, print_summary
from utils import cache


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Analyse all accounts a Twitter/X user follows.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    p.add_argument("--username", "-u", required=True, help="Target X username (without @)")
    p.add_argument(
        "--mode",
        choices=["api", "browser"],
        default="api",
        help="Data-collection mode (default: api)",
    )
    p.add_argument(
        "--max-following",
        type=int,
        default=1000,
        help="Maximum number of following accounts to process (default: 1000)",
    )
    p.add_argument(
        "--cookies",
        default="cookies.json",
        help="Path to cookies JSON file (browser mode only, default: cookies.json)",
    )
    p.add_argument(
        "--output-dir",
        default="output",
        help="Directory for output files (default: output/)",
    )
    p.add_argument(
        "--no-ai",
        action="store_true",
        help="Skip OpenAI summarisation and use rule-based summaries only",
    )
    p.add_argument(
        "--model",
        default="gpt-4o-mini",
        help="OpenAI model to use (default: gpt-4o-mini)",
    )
    p.add_argument(
        "--headless",
        action="store_true",
        default=True,
        help="Run browser in headless mode (browser mode, default: True)",
    )
    p.add_argument(
        "--no-headless",
        dest="headless",
        action="store_false",
        help="Show browser window (browser mode)",
    )
    p.add_argument(
        "--clear-cache",
        action="store_true",
        help="Clear expired cache entries before running",
    )
    p.add_argument(
        "--concurrency",
        type=int,
        default=20,
        help="Number of concurrent AI summary requests (default: 20)",
    )
    return p.parse_args()


async def run(args: argparse.Namespace) -> None:
    if args.clear_cache:
        removed = cache.clear_expired()
        print(f"Cache: removed {removed} expired entries.")

    # ------------------------------------------------------------------
    # Step 1 — Scrape
    # ------------------------------------------------------------------
    print(f"\n[1/3] Collecting data (mode={args.mode}) for @{args.username} ...")

    if args.mode == "api":
        from scraper.api_scraper import scrape
        raw_users = await scrape(args.username, max_following=args.max_following)
    else:
        from scraper.browser_scraper import scrape
        raw_users = await scrape(
            args.username,
            cookies_path=args.cookies,
            max_following=args.max_following,
            headless=args.headless,
        )

    if not raw_users:
        print("No users collected. Exiting.")
        sys.exit(1)

    # ------------------------------------------------------------------
    # Step 2 — Analyse (sync, fast)
    # ------------------------------------------------------------------
    print(f"\n[2/3] Analysing {len(raw_users)} profiles ...")
    analysed = []
    for user in tqdm(raw_users, desc="Analysing", unit="user"):
        analysed.append(analyze(user))

    # ------------------------------------------------------------------
    # Step 3 — Summarise
    # ------------------------------------------------------------------
    print(f"\n[3/3] Generating summaries ({'AI' if not args.no_ai else 'rule-based'}) ...")
    summarizer = Summarizer(model=args.model) if not args.no_ai else Summarizer(api_key="disabled_placeholder")
    if args.no_ai:
        # force rule-based by clearing the client
        summarizer._enabled = False

    final = await summarizer.summarize_batch(analysed, concurrency=args.concurrency)

    # ------------------------------------------------------------------
    # Output
    # ------------------------------------------------------------------
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    json_path = out_dir / f"{args.username}_{ts}.json"
    report_path = out_dir / f"{args.username}_{ts}.txt"

    # Strip internal fields before saving
    output_records = []
    for u in final:
        output_records.append(
            {
                "username": u.get("username", ""),
                "name": u.get("name", ""),
                "bio": u.get("bio", ""),
                "topics": u.get("topics", []),
                "tone": u.get("tone", ""),
                "activity_level": u.get("activity_level", ""),
                "summary": u.get("summary", ""),
            }
        )

    save_json(output_records, str(json_path))
    save_report(output_records, str(report_path))
    print_summary(final)

    print(f"Results saved:")
    print(f"  JSON   → {json_path}")
    print(f"  Report → {report_path}")


def main() -> None:
    args = parse_args()
    try:
        asyncio.run(run(args))
    except KeyboardInterrupt:
        print("\nInterrupted by user.")
        sys.exit(0)
    except Exception as exc:
        print(f"\nFatal error: {exc}")
        sys.exit(1)


if __name__ == "__main__":
    main()
