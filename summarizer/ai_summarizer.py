"""
OpenAI-powered summariser.

Uses gpt-4o-mini by default (cheap, fast, good enough).
Falls back to a rule-based summary if the API key is missing.
"""

import asyncio
import os
from typing import Dict, Any, List, Optional

from openai import AsyncOpenAI, RateLimitError, APIStatusError

from utils import cache, rate_limiter


_MODEL = "gpt-4o-mini"
_MAX_TOKENS = 200
_TWEET_SAMPLE = 20   # send at most this many tweets to save tokens

_SYSTEM_PROMPT = (
    "You are a concise social-media analyst. "
    "When given a Twitter user's bio and recent tweets, "
    "produce a short 2-3 sentence personality description."
)

_USER_TEMPLATE = """Analyze this Twitter user based on their tweets and bio.
Describe:
1. Main topics they post about
2. Writing style / tone
3. Likely interests or profession
4. Overall vibe

Bio: {bio}

Recent tweets:
{tweets}

Keep the answer under 3 sentences. Be direct and specific."""


class Summarizer:
    def __init__(self, api_key: Optional[str] = None, model: str = _MODEL):
        key = api_key or os.environ.get("OPENAI_API_KEY")
        self._enabled = bool(key)
        self._client = AsyncOpenAI(api_key=key) if key else None
        self._model = model
        # conservative: 500 req/min for tier-1
        self._limiter = rate_limiter.RateLimiter(
            calls_per_window=450, window_seconds=60.0
        )

    async def summarize(self, user: Dict[str, Any]) -> str:
        username = user.get("username", "?")
        cache_key = f"summary:{username}"
        cached = cache.get(cache_key, ttl_hours=168)  # 1 week
        if cached:
            return cached

        if not self._enabled:
            summary = _rule_based_summary(user)
            cache.set(cache_key, summary)
            return summary

        bio = (user.get("bio") or "").strip() or "(no bio)"
        tweets: List[str] = user.get("cleaned_tweets") or user.get("tweets") or []
        sample = tweets[:_TWEET_SAMPLE]
        tweet_block = "\n".join(f"- {t}" for t in sample) or "(no tweets available)"

        prompt = _USER_TEMPLATE.format(bio=bio, tweets=tweet_block)

        await self._limiter.acquire()
        backoff = 2.0
        for attempt in range(4):
            try:
                resp = await self._client.chat.completions.create(
                    model=self._model,
                    messages=[
                        {"role": "system", "content": _SYSTEM_PROMPT},
                        {"role": "user", "content": prompt},
                    ],
                    max_tokens=_MAX_TOKENS,
                    temperature=0.7,
                )
                summary = resp.choices[0].message.content.strip()
                cache.set(cache_key, summary)
                return summary
            except RateLimitError:
                await asyncio.sleep(backoff)
                backoff *= 2
            except APIStatusError as exc:
                if exc.status_code >= 500:
                    await asyncio.sleep(backoff)
                    backoff *= 2
                else:
                    break
            except Exception:
                break

        # Fallback
        summary = _rule_based_summary(user)
        cache.set(cache_key, summary)
        return summary

    async def summarize_batch(
        self,
        users: List[Dict[str, Any]],
        concurrency: int = 20,
    ) -> List[Dict[str, Any]]:
        sem = asyncio.Semaphore(concurrency)

        async def _one(user: Dict[str, Any]) -> Dict[str, Any]:
            async with sem:
                summary = await self.summarize(user)
                return {**user, "summary": summary}

        tasks = [_one(u) for u in users]
        results = await asyncio.gather(*tasks, return_exceptions=False)
        return list(results)


# ---------------------------------------------------------------------------
# Fallback: rule-based summary (no API needed)
# ---------------------------------------------------------------------------

def _rule_based_summary(user: Dict[str, Any]) -> str:
    username = user.get("username", "this user")
    topics: List[str] = user.get("topics") or []
    tone: str = user.get("tone") or "neutral"
    activity: str = user.get("activity_level") or "moderate"
    bio = (user.get("bio") or "").strip()

    topic_str = ", ".join(topics[:3]) if topics else "various subjects"
    parts = [f"@{username} tweets mainly about {topic_str}."]
    if bio:
        parts.append(f'Their bio reads: "{bio[:80]}".')
    parts.append(f"Tone is {tone}; activity level is {activity}.")
    return " ".join(parts)
