import json
from pathlib import Path
from typing import List, Dict, Any
from datetime import datetime


def save_json(results: List[Dict[str, Any]], path: str) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)


def save_report(results: List[Dict[str, Any]], path: str) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lines = [
        f"Twitter Follower Analysis Report",
        f"Generated: {timestamp}",
        f"Total accounts: {len(results)}",
        "=" * 60,
        "",
    ]
    for user in results:
        username = user.get("username", "unknown")
        bio = user.get("bio", "").strip() or "(no bio)"
        topics = ", ".join(user.get("topics", [])) or "—"
        tone = user.get("tone", "—")
        summary = user.get("summary", "—")
        activity = user.get("activity_level", "—")

        lines += [
            f"@{username}",
            f"  Bio     : {bio[:120]}",
            f"  Topics  : {topics}",
            f"  Tone    : {tone}",
            f"  Activity: {activity}",
            f"  Summary : {summary}",
            "",
        ]

    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def print_summary(results: List[Dict[str, Any]]) -> None:
    print(f"\n{'='*60}")
    print(f"Analysis complete — {len(results)} accounts processed")
    failed = [r for r in results if r.get("error")]
    if failed:
        print(f"  {len(failed)} accounts had errors")
    print(f"{'='*60}\n")
    for user in results[:5]:
        username = user.get("username", "?")
        summary = user.get("summary", "(no summary)")
        print(f"  @{username}: {summary}")
    if len(results) > 5:
        print(f"  ... and {len(results) - 5} more (see output files)")
    print()
