"""
Lightweight rule-based text analyser.

Detects:
  - main topics (AI, crypto, politics, etc.)
  - tone (serious, sarcastic, shitposting, educational, …)
  - activity level (very active / active / moderate / low)
"""

import re
from typing import Dict, Any, List, Tuple


# ---------------------------------------------------------------------------
# Topic keyword map  (topic_label → [keywords])
# ---------------------------------------------------------------------------
_TOPICS: Dict[str, List[str]] = {
    "AI/ML": [
        "ai", "artificial intelligence", "machine learning", "deep learning",
        "llm", "gpt", "openai", "anthropic", "claude", "chatgpt", "neural",
        "transformer", "diffusion", "generative", "embedding", "fine-tuning",
        "rag", "agent", "langchain",
    ],
    "Crypto/Web3": [
        "bitcoin", "btc", "ethereum", "eth", "crypto", "blockchain", "nft",
        "defi", "solana", "sol", "doge", "token", "web3", "wallet", "altcoin",
        "binance", "coinbase", "hodl", "sats", "on-chain",
    ],
    "Tech/Programming": [
        "code", "coding", "programming", "developer", "software", "github",
        "python", "javascript", "typescript", "rust", "linux", "open source",
        "startup", "saas", "api", "cloud", "devops", "kubernetes", "docker",
    ],
    "Politics": [
        "politics", "election", "democrat", "republican", "president", "senate",
        "congress", "government", "policy", "vote", "trump", "biden", "liberal",
        "conservative", "freedom", "rights", "protest", "constitution",
    ],
    "Finance/Investing": [
        "stock", "stocks", "market", "investing", "trading", "hedge fund",
        "portfolio", "equity", "dividend", "nasdaq", "spy", "options",
        "earnings", "vc", "venture", "fund", "roi",
    ],
    "Science": [
        "science", "research", "study", "physics", "biology", "chemistry",
        "astronomy", "space", "nasa", "climate", "evolution", "genome",
        "quantum", "neuroscience",
    ],
    "Gaming": [
        "game", "gaming", "esports", "steam", "playstation", "xbox",
        "nintendo", "minecraft", "fortnite", "league of legends", "fps",
        "rpg", "indie game",
    ],
    "Sports": [
        "nba", "nfl", "football", "basketball", "soccer", "tennis",
        "baseball", "mlb", "mls", "premier league", "goal", "touchdown",
        "playoff", "championship",
    ],
    "Entertainment": [
        "movie", "film", "netflix", "series", "tv show", "music", "concert",
        "album", "spotify", "celebrity", "hollywood", "anime", "manga",
    ],
    "Philosophy/Ideas": [
        "philosophy", "meaning", "consciousness", "ethics", "morality",
        "rationalism", "epistemology", "stoic", "existential", "mindset",
        "wisdom", "truth", "belief",
    ],
    "Health/Fitness": [
        "health", "fitness", "gym", "workout", "diet", "nutrition",
        "mental health", "meditation", "yoga", "running", "sleep",
        "biohacking",
    ],
    "Memes/Humor": [
        "meme", "lol", "lmao", "kek", "based", "cringe", "cope", "seethe",
        "ratio", "touch grass", "ngl", "fr fr", "no cap", "bruh", "bro",
        "irl", "irl moment",
    ],
}

# ---------------------------------------------------------------------------
# Tone signals
# ---------------------------------------------------------------------------
_TONE_SIGNALS: Dict[str, List[str]] = {
    "sarcastic": [
        "totally", "oh wow", "wow so", "amazing how", "shocking",
        "\"certainly\"", "/s", "definitely not", "very cool", "great idea",
        "brilliant", "sure jan", "okay buddy", "yikes",
    ],
    "shitposting": [
        "lmao", "lol", "bruh", "lmaooo", "💀", "😭", "🤣", "ratio",
        "skill issue", "cope", "seethe", "based", "cringe", "w", "L",
        "fax", "no printer", "frfr",
    ],
    "educational": [
        "thread:", "a thread", "here's why", "here is why", "explained",
        "breakdown", "lesson", "how to", "tip:", "pro tip", "tldr",
        "summary", "key insight", "note:", "important:",
    ],
    "serious": [
        "data shows", "according to", "research", "evidence", "study",
        "analysis", "report", "survey", "statistics", "fact",
        "importantly", "critical", "significant",
    ],
    "motivational": [
        "you can", "believe in", "don't give up", "keep going", "grind",
        "hustle", "success", "mindset", "level up", "build", "dream",
    ],
    "analytical": [
        "because", "therefore", "thus", "however", "on the other hand",
        "in contrast", "the reason", "this means", "implication",
        "consider", "perspective",
    ],
}

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
_URL_RE = re.compile(r"https?://\S+|www\.\S+", re.I)
_MENTION_RE = re.compile(r"@\w+")
_HASHTAG_RE = re.compile(r"#\w+")
_WHITESPACE_RE = re.compile(r"\s{2,}")


def clean_text(text: str) -> str:
    text = _URL_RE.sub(" ", text)
    text = _MENTION_RE.sub(" ", text)
    text = _HASHTAG_RE.sub(" ", text)
    text = _WHITESPACE_RE.sub(" ", text)
    return text.strip()


def _count_keywords(text_lower: str, keywords: List[str]) -> int:
    return sum(1 for kw in keywords if kw in text_lower)


def detect_topics(tweets: List[str], bio: str, top_n: int = 5) -> List[str]:
    combined = " ".join([bio] + tweets).lower()
    scores: Dict[str, int] = {}
    for topic, keywords in _TOPICS.items():
        score = _count_keywords(combined, keywords)
        if score:
            scores[topic] = score
    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    return [t for t, _ in ranked[:top_n]]


def detect_tone(tweets: List[str]) -> str:
    if not tweets:
        return "unknown"
    combined = " ".join(tweets).lower()
    scores: Dict[str, int] = {}
    for tone, signals in _TONE_SIGNALS.items():
        score = _count_keywords(combined, signals)
        if score:
            scores[tone] = score
    if not scores:
        return "neutral"
    return ", ".join(t for t, _ in sorted(scores.items(), key=lambda x: x[1], reverse=True)[:2])


def detect_activity(tweet_count: int) -> str:
    if tweet_count >= 40:
        return "very active"
    if tweet_count >= 20:
        return "active"
    if tweet_count >= 5:
        return "moderate"
    return "low"


def analyze(user_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Accepts a dict with keys: username, bio, tweets
    Returns enriched dict with topics, tone, activity_level, cleaned_tweets.
    """
    bio = user_data.get("bio", "") or ""
    raw_tweets: List[str] = user_data.get("tweets", []) or []

    cleaned = [clean_text(t) for t in raw_tweets if t.strip()]
    cleaned = [t for t in cleaned if t]

    topics = detect_topics(cleaned, bio)
    tone = detect_tone(cleaned)
    activity = detect_activity(len(cleaned))

    return {
        **user_data,
        "bio": bio,
        "cleaned_tweets": cleaned,
        "topics": topics,
        "tone": tone,
        "activity_level": activity,
    }
