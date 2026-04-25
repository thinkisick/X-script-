"""
Playwright-based fallback scraper.

How it works:
  1. Load cookies from a JSON file (exported from browser devtools or editthiscookie).
  2. Navigate to x.com/{username}/following and scroll to collect all usernames.
  3. Visit each profile page to extract bio + recent tweets.

Cookie export instructions:
  - Chrome/Edge: open DevTools → Application → Cookies → right-click → "Copy all as JSON"
    OR install the "EditThisCookie" extension and export.
  - Firefox: install "Cookie Quick Manager" and export as JSON.
  - Save the file as cookies.json and pass --cookies cookies.json.
"""

import asyncio
import json
import random
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from playwright.async_api import async_playwright, Page, BrowserContext, TimeoutError as PWTimeout
from tqdm import tqdm

from utils import cache
from utils.rate_limiter import SyncRateLimiter


BASE = "https://x.com"
_SCROLL_PAUSE = (1.2, 2.5)  # random sleep range in seconds
_PAGE_TIMEOUT = 30_000       # ms
_MAX_RETRIES = 3


def _jitter(lo: float, hi: float) -> float:
    return random.uniform(lo, hi)


async def _scroll_to_bottom(page: Page, max_scrolls: int = 300) -> None:
    prev_height = -1
    stale = 0
    for _ in range(max_scrolls):
        await page.evaluate("window.scrollBy(0, window.innerHeight * 2)")
        await asyncio.sleep(_jitter(*_SCROLL_PAUSE))
        height = await page.evaluate("document.body.scrollHeight")
        if height == prev_height:
            stale += 1
            if stale >= 4:
                break
        else:
            stale = 0
        prev_height = height


async def _extract_usernames_from_following_page(
    page: Page, username: str
) -> List[str]:
    url = f"{BASE}/{username}/following"
    await page.goto(url, wait_until="networkidle", timeout=_PAGE_TIMEOUT)
    await _scroll_to_bottom(page)

    # Collect all profile links that look like /<handle>
    handles = await page.evaluate(
        """() => {
            const links = document.querySelectorAll('a[href^="/"]');
            const handles = new Set();
            for (const a of links) {
                const href = a.getAttribute('href');
                // match /<handle> but exclude system paths
                if (/^\\/[A-Za-z0-9_]{1,15}$/.test(href) &&
                    !['home','explore','notifications','messages',
                      'search','settings','i','compose'].includes(href.slice(1))) {
                    handles.add(href.slice(1));
                }
            }
            return Array.from(handles);
        }"""
    )
    return handles


async def _extract_profile(page: Page, username: str) -> Dict[str, Any]:
    cache_key = f"browser:profile:{username}"
    cached = cache.get(cache_key)
    if cached:
        return cached

    url = f"{BASE}/{username}"
    for attempt in range(_MAX_RETRIES):
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=_PAGE_TIMEOUT)
            await asyncio.sleep(_jitter(1.0, 2.0))
            break
        except PWTimeout:
            if attempt == _MAX_RETRIES - 1:
                return {"username": username, "bio": "", "tweets": []}
            await asyncio.sleep(2 ** attempt)

    # Bio
    bio = ""
    try:
        bio_el = await page.query_selector('[data-testid="UserDescription"]')
        if bio_el:
            bio = (await bio_el.inner_text()).strip()
    except Exception:
        pass

    # Scroll a bit to load tweets
    await _scroll_to_bottom(page, max_scrolls=15)

    # Extract tweet texts
    tweets: List[str] = []
    try:
        tweet_els = await page.query_selector_all('[data-testid="tweetText"]')
        for el in tweet_els[:50]:
            text = (await el.inner_text()).strip()
            if text:
                tweets.append(text)
    except Exception:
        pass

    profile = {"username": username, "bio": bio, "tweets": tweets}
    cache.set(cache_key, profile)
    return profile


async def scrape(
    username: str,
    cookies_path: str = "cookies.json",
    max_following: int = 1000,
    headless: bool = True,
) -> List[Dict[str, Any]]:
    cookies_file = Path(cookies_path)
    if not cookies_file.exists():
        raise FileNotFoundError(
            f"Cookies file not found: {cookies_path}\n"
            "Export your x.com cookies and save them as cookies.json.\n"
            "See README.md for detailed instructions."
        )

    with open(cookies_file) as f:
        raw_cookies = json.load(f)

    # Normalise cookie format (EditThisCookie vs Playwright vs Netscape)
    def normalise(c: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "name": c.get("name", c.get("Name", "")),
            "value": c.get("value", c.get("Value", "")),
            "domain": c.get("domain", c.get("Domain", ".x.com")),
            "path": c.get("path", c.get("Path", "/")),
            "httpOnly": c.get("httpOnly", c.get("HttpOnly", False)),
            "secure": c.get("secure", c.get("Secure", True)),
            "sameSite": c.get("sameSite", "None"),
        }

    cookies = [normalise(c) for c in raw_cookies if c.get("name") or c.get("Name")]

    results: List[Dict[str, Any]] = []

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=headless)
        context: BrowserContext = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 900},
        )
        await context.add_cookies(cookies)

        page = await context.new_page()

        # Verify we are logged in
        await page.goto(f"{BASE}/home", wait_until="domcontentloaded", timeout=_PAGE_TIMEOUT)
        await asyncio.sleep(2)
        if "login" in page.url.lower() or "/i/flow/login" in page.url:
            await browser.close()
            raise RuntimeError(
                "Cookies are invalid or expired. "
                "Please re-export fresh cookies from your browser."
            )

        print(f"Logged in. Fetching following list for @{username} ...")
        cache_key = f"browser:following:{username}"
        handles = cache.get(cache_key)
        if not handles:
            handles = await _extract_usernames_from_following_page(page, username)
            handles = handles[:max_following]
            cache.set(cache_key, handles)

        print(f"  → {len(handles)} accounts found")

        for handle in tqdm(handles, desc="Scraping profiles", unit="user"):
            await asyncio.sleep(_jitter(0.8, 2.0))
            profile = await _extract_profile(page, handle)
            results.append(profile)

        await browser.close()

    return results
