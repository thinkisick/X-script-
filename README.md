# Twitter/X Follower Analyser

Fetch every account a given X (Twitter) user follows, collect their recent tweets, and generate a personality/interest summary for each one — powered by OpenAI `gpt-4o-mini`.

---

## Features

| Feature | Detail |
|---|---|
| **Two collection modes** | Official API v2 **or** Playwright browser automation |
| **AI summaries** | OpenAI `gpt-4o-mini` (falls back to rule-based if key absent) |
| **Topic detection** | AI/ML, Crypto, Tech, Politics, Finance, Gaming, Sports, … |
| **Tone detection** | Sarcastic, educational, shitposting, analytical, … |
| **Caching** | JSON cache under `.cache/` — skip re-fetching same users |
| **Async** | Fully async HTTP + concurrent AI calls |
| **Progress bars** | `tqdm` throughout |
| **1000+ users** | Handles large following lists with pagination |

---

## Quick Start

```bash
# 1. Clone & enter
git clone https://github.com/thinkisick/x-script-
cd x-script-

# 2. Create a virtual env
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Install Playwright browsers (Option B only)
playwright install chromium

# 5. Copy and fill in environment variables
cp .env.example .env
# Edit .env and add your keys

# 6. Run
python main.py --username thinkisick --mode api
```

---

## Configuration

Copy `.env.example` to `.env` and fill in the values:

```env
TWITTER_BEARER_TOKEN=...   # required for --mode api
OPENAI_API_KEY=...         # optional — AI summaries
```

---

## Data Collection Modes

### Option A — Official API (`--mode api`)

Uses the **Twitter/X API v2** with app-only Bearer Token authentication.

**Getting your Bearer Token:**

1. Go to [developer.twitter.com](https://developer.twitter.com/en/portal/dashboard)
2. Create a project and an app (Free tier works for read-only access)
3. Navigate to your app → **Keys and Tokens** → **Bearer Token**
4. Copy the token into `.env` as `TWITTER_BEARER_TOKEN`

**API limits (Free tier):**

| Endpoint | Limit |
|---|---|
| GET /users/by/username | 500 req / 24h per app |
| GET /users/:id/following | 15 req / 15 min |
| GET /users/:id/tweets | 1500 req / 15 min (user auth) |

For large following lists (1000+), you may hit rate limits. The scraper automatically backs off and retries.

---

### Option B — Browser Automation (`--mode browser`)

Uses **Playwright** (headless Chromium) with your exported cookies.

**Exporting cookies from Chrome/Edge:**

1. Log in to [x.com](https://x.com) in Chrome or Edge
2. Open DevTools (`F12`) → **Application** → **Cookies** → `https://x.com`
3. You need to export as JSON. The easiest way is the **EditThisCookie** extension:
   - Install [EditThisCookie](https://chrome.google.com/webstore/detail/editthiscookie/fngmhnnpilhplaeedifhccceomclgfbg)
   - Visit x.com → click the extension icon → **Export** (saves clipboard)
   - Paste into a file named `cookies.json`

**Exporting cookies from Firefox:**

1. Install [Cookie Quick Manager](https://addons.mozilla.org/en-US/firefox/addon/cookie-quick-manager/)
2. Visit x.com → click the extension → **Export for current site** → JSON
3. Save as `cookies.json`

**Running browser mode:**

```bash
python main.py --username thinkisick --mode browser --cookies cookies.json
```

> **Tip:** Use `--no-headless` to see the browser window while it works.

> **Note:** Cookies expire. If you get a "Cookies are invalid" error, re-export them.

---

## CLI Reference

```
usage: main.py [-h] --username USERNAME [--mode {api,browser}]
               [--max-following MAX_FOLLOWING] [--cookies COOKIES]
               [--output-dir OUTPUT_DIR] [--no-ai] [--model MODEL]
               [--no-headless] [--clear-cache] [--concurrency CONCURRENCY]

options:
  --username, -u      Target X username (without @)                [required]
  --mode              api | browser                                [default: api]
  --max-following     Max accounts to process                      [default: 1000]
  --cookies           Path to cookies JSON (browser mode)          [default: cookies.json]
  --output-dir        Output directory                             [default: output/]
  --no-ai             Use rule-based summaries instead of OpenAI
  --model             OpenAI model                                 [default: gpt-4o-mini]
  --no-headless       Show browser window
  --clear-cache       Remove expired cache entries before running
  --concurrency       Concurrent AI summary requests               [default: 20]
```

---

## Output

Both files are saved in `output/` (or your `--output-dir`):

### JSON (`<username>_<timestamp>.json`)

```json
[
  {
    "username": "elonmusk",
    "name": "Elon Musk",
    "bio": "...",
    "topics": ["Tech/Programming", "AI/ML", "Politics"],
    "tone": "shitposting, sarcastic",
    "activity_level": "very active",
    "summary": "Tweets prolifically about AI, rockets, and free speech..."
  }
]
```

### Text report (`<username>_<timestamp>.txt`)

```
Twitter Follower Analysis Report
Generated: 2025-01-15 14:32:01
Total accounts: 342
============================================================

@someuser
  Bio     : Building the future of X
  Topics  : AI/ML, Tech/Programming, Finance/Investing
  Tone    : educational, analytical
  Activity: very active
  Summary : Focused on AI and startup investing...
```

---

## Project Structure

```
x-script-/
├── main.py                     # CLI entry point
├── scraper/
│   ├── api_scraper.py          # Twitter API v2 (Option A)
│   └── browser_scraper.py      # Playwright scraper (Option B)
├── analyzer/
│   └── text_analyzer.py        # Topic + tone detection
├── summarizer/
│   └── ai_summarizer.py        # OpenAI GPT summarisation
├── utils/
│   ├── cache.py                # File-based JSON cache
│   ├── rate_limiter.py         # Async + sync token-bucket limiters
│   └── output.py               # JSON / text report writers
├── requirements.txt
├── .env.example
└── README.md
```

---

## Caching

Fetched data is cached in `.cache/` as hashed JSON files with a 24-hour TTL (summaries: 7 days).

- Re-running the same username reuses cached data instantly.
- Use `--clear-cache` to remove stale entries.
- Delete `.cache/` manually to force a full re-fetch.

---

## Performance Notes

- **API mode:** following-list pagination is the bottleneck (~15 req/15 min on free tier). Tweet fetching is async and concurrent.
- **Browser mode:** each profile page visit takes 2–4 s including scroll time. For 1000 users expect ~1–2 hours. Intermediate results are cached so interrupted runs can resume.
- **AI summaries:** batched with configurable concurrency (`--concurrency`). At $0.15/1M input tokens (gpt-4o-mini), analysing 1000 users costs roughly $0.10–0.30.

---

## X / Twitter ToS Notice

- **Option A** uses the official API and is fully compliant with X's Developer Agreement.
- **Option B** uses browser automation with your own authenticated session. This is against X's Terms of Service. Use it only for personal research on your own account's data, and avoid excessive request rates. The scraper includes rate-limiting delays to be respectful of X's infrastructure.

---

## Troubleshooting

| Error | Fix |
|---|---|
| `TWITTER_BEARER_TOKEN is not set` | Add the token to `.env` or export the env var |
| `Cookies are invalid or expired` | Re-export cookies from your browser |
| `User not found` | Check the username spelling (no `@`) |
| `Rate limit hit` | The scraper auto-retries; for API mode consider upgrading tier |
| `playwright install` needed | Run `playwright install chromium` |
