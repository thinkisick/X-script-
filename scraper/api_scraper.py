"""
Twitter API v2 scraper using the Bearer Token (app-only auth).

Endpoints used:
  GET /2/users/by/username/:username        — look up a user by name
  GET /2/users/:id/following                — paginated following list
  GET /2/users/:id/tweets                   — recent tweets per user
"""

import asyncio
import os
from typing import List, Dict, Any, Optional

import httpx
from tqdm.asyncio import tqdm as atqdm

from utils import cache, rate_limiter


BASE_URL = "https://api.twitter.com/2"

_USER_FIELDS = "id,name,username,description,public_metrics,location,entities"
_TWEET_FIELDS = "id,text,created_at,public_metrics,entities"
_EXPANSIONS = "author_id"

_TWEETS_PER_USER = 50  # max allowed per request without pagination


class APIError(Exception):
    pass


class TwitterAPIv2:
    def __init__(self, bearer_token: Optional[str] = None, max_rps: int = 15):
        token = bearer_token or os.environ.get("TWITTER_BEARER_TOKEN")
        if not token:
            raise APIError(
                "TWITTER_BEARER_TOKEN is not set. "
                "Export it or pass --bearer-token on the CLI."
            )
        self._headers = {"Authorization": f"Bearer {token}"}
        self._limiter = rate_limiter.RateLimiter(
            calls_per_window=max_rps, window_seconds=1.0
        )
        self._client: Optional[httpx.AsyncClient] = None

    async def __aenter__(self):
        self._client = httpx.AsyncClient(
            headers=self._headers, timeout=30.0, http2=True
        )
        return self

    async def __aexit__(self, *_):
        if self._client:
            await self._client.aclose()

    async def _get(
        self, path: str, params: Dict[str, Any], retries: int = 3
    ) -> Dict[str, Any]:
        await self._limiter.acquire()
        url = f"{BASE_URL}{path}"
        backoff = 2.0
        last_exc: Exception = RuntimeError("no attempt made")
        for attempt in range(retries):
            try:
                resp = await self._client.get(url, params=params)
                if resp.status_code == 429:
                    reset = int(resp.headers.get("x-rate-limit-reset", 0))
                    wait = max(reset - asyncio.get_event_loop().time(), backoff)
                    await asyncio.sleep(min(wait, 60))
                    backoff *= 2
                    continue
                if resp.status_code == 503:
                    await asyncio.sleep(backoff)
                    backoff *= 2
                    continue
                resp.raise_for_status()
                return resp.json()
            except (httpx.NetworkError, httpx.TimeoutException) as exc:
                last_exc = exc
                await asyncio.sleep(backoff)
                backoff *= 2
        raise APIError(f"Request to {path} failed after {retries} retries: {last_exc}")

    async def get_user_by_username(self, username: str) -> Dict[str, Any]:
        cached = cache.get(f"user:{username}")
        if cached:
            return cached
        data = await self._get(
            f"/users/by/username/{username}",
            {"user.fields": _USER_FIELDS},
        )
        user = data.get("data", {})
        cache.set(f"user:{username}", user)
        return user

    async def get_following(
        self, user_id: str, max_results: int = 1000
    ) -> List[Dict[str, Any]]:
        cache_key = f"following:{user_id}"
        cached = cache.get(cache_key)
        if cached:
            return cached

        following: List[Dict[str, Any]] = []
        pagination_token: Optional[str] = None
        per_page = min(max_results, 1000)

        while True:
            params: Dict[str, Any] = {
                "max_results": per_page,
                "user.fields": _USER_FIELDS,
            }
            if pagination_token:
                params["pagination_token"] = pagination_token

            data = await self._get(f"/users/{user_id}/following", params)
            batch = data.get("data", [])
            following.extend(batch)

            meta = data.get("meta", {})
            pagination_token = meta.get("next_token")
            if not pagination_token or len(following) >= max_results:
                break

        cache.set(cache_key, following)
        return following[:max_results]

    async def get_recent_tweets(
        self, user_id: str, max_results: int = _TWEETS_PER_USER
    ) -> List[str]:
        cache_key = f"tweets:{user_id}"
        cached = cache.get(cache_key)
        if cached:
            return cached

        clamped = max(5, min(max_results, 100))
        params: Dict[str, Any] = {
            "max_results": clamped,
            "tweet.fields": _TWEET_FIELDS,
            "exclude": "retweets,replies",
        }
        try:
            data = await self._get(f"/users/{user_id}/tweets", params)
        except APIError:
            return []

        tweets = [t.get("text", "") for t in data.get("data", [])]
        cache.set(cache_key, tweets)
        return tweets


async def scrape(username: str, max_following: int = 1000) -> List[Dict[str, Any]]:
    """
    Entry point: returns a list of raw user dicts with 'tweets' key added.
    """
    async with TwitterAPIv2() as api:
        root_user = await api.get_user_by_username(username)
        if not root_user:
            raise APIError(f"User '@{username}' not found.")

        user_id = root_user["id"]
        print(f"Fetching following list for @{username} (id={user_id}) ...")
        following = await api.get_following(user_id, max_results=max_following)
        print(f"  → {len(following)} accounts found")

        results: List[Dict[str, Any]] = []

        async def enrich(user: Dict[str, Any]) -> Dict[str, Any]:
            uid = user.get("id", "")
            tweets = await api.get_recent_tweets(uid)
            return {
                "username": user.get("username", ""),
                "name": user.get("name", ""),
                "bio": user.get("description", ""),
                "tweets": tweets,
            }

        tasks = [enrich(u) for u in following]
        for coro in atqdm(
            asyncio.as_completed(tasks),
            total=len(tasks),
            desc="Fetching tweets",
            unit="user",
        ):
            result = await coro
            results.append(result)

    return results
