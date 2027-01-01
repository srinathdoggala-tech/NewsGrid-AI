"""One day's news by topic. Supports key-free Indian RSS + JSON-LD (default) and World News API.

Try it:
    python news.py 2026-12-30

Env vars:
    NEWS_PROVIDER: "auto" (default), "rss", or "worldnewsapi"
    NEWS_TIMEZONE: "UTC" (default) or "IST" (UTC+05:30)
    WORLD_NEWS_API_KEY: used when NEWS_PROVIDER is "worldnewsapi" or "auto" with a key set.
"""
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

API = "https://api.worldnewsapi.com/search-news"
TOPICS = {"sports": "sports", "entertainment": "entertainment", "current_affairs": "politics,business,technology"}
PER_TOPIC = 30
PER_TOPIC_RSS = {"sports": 12, "entertainment": 12, "current_affairs": 16}
MIN_CHARS = 700
MAX_RESPONSE_BYTES = 5 * 1024 * 1024  # 5 MB cap on fetched RSS/HTML pages
USER_AGENT = "Mozilla/5.0 (compatible; NewsGridAI/2.1)"
IST = timezone(timedelta(hours=5, minutes=30))

RSS_FEEDS = {
    "sports": [
        ("The Indian Express", "https://indianexpress.com/section/sports/feed/"),
        ("The Indian Express", "https://indianexpress.com/section/sports/cricket/feed/"),
        ("The Indian Express", "https://indianexpress.com/section/sports/football/feed/"),
        ("The Hindu", "https://www.thehindu.com/sport/feeder/default.rss"),
    ],
    "entertainment": [
        ("The Indian Express", "https://indianexpress.com/section/entertainment/feed/"),
        ("The Indian Express", "https://indianexpress.com/section/entertainment/bollywood/feed/"),
        ("The Hindu", "https://www.thehindu.com/entertainment/feeder/default.rss"),
    ],
    "current_affairs": [
        ("The Indian Express", "https://indianexpress.com/section/india/feed/"),
        ("The Indian Express", "https://indianexpress.com/section/world/feed/"),
        ("The Indian Express", "https://indianexpress.com/section/political-pulse/feed/"),
        ("The Indian Express", "https://indianexpress.com/section/business/feed/"),
        ("The Indian Express", "https://indianexpress.com/section/technology/feed/"),
        ("The Indian Express", "https://indianexpress.com/section/explained/feed/"),
        ("The Hindu", "https://www.thehindu.com/business/feeder/default.rss"),
        ("The Hindu", "https://www.thehindu.com/sci-tech/technology/feeder/default.rss"),
        ("The Hindu", "https://www.thehindu.com/news/international/feeder/default.rss"),
    ],
}

PAYWALL_MARKERS = ("subscribe to continue reading", "this content is for subscribers only")


def load_env():
    path = Path(__file__).with_name(".env")
    for line in path.read_text(encoding="utf-8-sig").splitlines() if path.exists() else []:
        key, sep, value = line.partition("=")
        if sep and value.strip() and not key.startswith("#"):
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def get_target_timezone():
    load_env()
    tz = os.environ.get("NEWS_TIMEZONE", "UTC").strip().upper()
    return IST if tz == "IST" else timezone.utc


def _get(params):
    load_env()
    key = os.environ.get("WORLD_NEWS_API_KEY")
    if not key:
        raise SystemExit("Add WORLD_NEWS_API_KEY to the .env file first.")
    request = urllib.request.Request(f"{API}?{urllib.parse.urlencode(params)}",
                                     headers={"x-api-key": key, "User-Agent": "news-crossword/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            print("News API points left today:", response.headers.get("X-API-Quota-Left"), file=sys.stderr)
            return json.load(response)
    except urllib.error.HTTPError as error:
        reason = {401: "the key was rejected", 402: "today's points are used up (they reset at midnight UTC)",
                  429: "too many requests at once"}.get(error.code, error.reason)
        raise SystemExit(f"World News API error {error.code}: {reason}")


_DEFAULT_GET = _get


def _canonical_url(url):
    parts = urllib.parse.urlsplit(url.strip())
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc.lower(), parts.path.rstrip("/"), "", ""))


def _is_english(text):
    return text.lower().count(" the ") >= 3


def _parse_iso_date(value, tz=None):
    if not value:
        return None
    target_tz = tz or get_target_timezone()
    raw = str(value).strip()
    try:
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is None:
            return dt.date().isoformat()
        return dt.astimezone(target_tz).date().isoformat()
    except ValueError:
        return raw[:10] if re.match(r"^\d{4}-\d{2}-\d{2}", raw) else None


def _parse_iso_utc_date(value):
    return _parse_iso_date(value, tz=timezone.utc)


def _parse_rss_date(raw, tz=None):
    if not raw:
        return None
    target_tz = tz or get_target_timezone()
    try:
        return parsedate_to_datetime(raw.strip()).astimezone(target_tz).date().isoformat()
    except Exception:
        return _parse_iso_date(raw, tz=target_tz)


def _walk_jsonld(obj):
    if isinstance(obj, list):
        for item in obj:
            yield from _walk_jsonld(item)
    elif isinstance(obj, dict):
        yield obj
        if "@graph" in obj:
            yield from _walk_jsonld(obj["@graph"])


def extract_jsonld_article(page_html, tz=None):
    """Extract (headline, article_body, published_date) from Schema.org JSON-LD."""
    best = (None, None, None)
    for match in re.finditer(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', page_html, re.S | re.I):
        raw = match.group(1).strip()
        if not raw:
            continue
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            try:
                data = json.loads(re.sub(r"[\x00-\x1f]", " ", raw))
            except json.JSONDecodeError:
                continue
        for node in _walk_jsonld(data):
            body = node.get("articleBody")
            if not body or not isinstance(body, str):
                continue
            cleaned = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body))).strip()
            if len(cleaned) > len(best[1] or ""):
                headline = html.unescape(str(node.get("headline") or "")).strip() or None
                pub_date = _parse_iso_date(node.get("datePublished"), tz=tz)
                best = (headline, cleaned, pub_date)
    return best


def extract_meta_fallback(page_html, tz=None):
    """Fallback if JSON-LD articleBody is missing: require article:published_time meta tag + body paragraphs."""
    meta_pub = re.search(r'<meta[^>]+(?:property|name)=["\']article:published_time["\'][^>]+content=["\']([^"\']+)["\']', page_html, re.I)
    if not meta_pub:
        meta_pub = re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+(?:property|name)=["\']article:published_time["\']', page_html, re.I)
    pub_date = _parse_iso_date(meta_pub.group(1), tz=tz) if meta_pub else None
    paras = [html.unescape(re.sub(r"<[^>]+>", " ", p)).strip() for p in re.findall(r"<p[^>]*>(.*?)</p>", page_html, re.S | re.I)]
    long_paras = [" ".join(p.split()) for p in paras if len(p) >= 80]
    body = " ".join(long_paras) if long_paras else None
    return None, body, pub_date


def _fetch_url(url, timeout=15, retries=2):
    last_err = None
    for attempt in range(retries):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept-Language": "en-IN,en;q=0.9"})
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw = response.read(MAX_RESPONSE_BYTES + 1)
                if len(raw) > MAX_RESPONSE_BYTES:
                    raise ValueError(f"Fetched page exceeded {MAX_RESPONSE_BYTES} bytes")
                return raw
        except urllib.error.HTTPError as err:
            last_err = err
            if err.code < 500 or attempt + 1 >= retries:
                raise
            time.sleep(1.5 * (attempt + 1))
        except Exception as err:
            last_err = err
            if attempt + 1 >= retries:
                raise
            time.sleep(1.5 * (attempt + 1))
    raise last_err


def _parse_feed_items(feed_xml, topic, source_name, day, tz=None):
    root = ET.fromstring(feed_xml)
    items = []
    for item in root.findall(".//item"):
        title = html.unescape((item.findtext("title") or "")).strip()
        link = (item.findtext("link") or "").strip()
        pub_day = _parse_rss_date(item.findtext("pubDate") or "", tz=tz)
        if pub_day == day and title and link.startswith("http"):
            items.append({"topic": topic, "source_name": source_name, "title": title, "url": link, "published_date": day})
    return items


def _fetch_article_text(candidate):
    tz = get_target_timezone()
    page = _fetch_url(candidate["url"], timeout=15, retries=2).decode("utf-8", "replace")
    headline, body, pub_date = extract_jsonld_article(page, tz=tz)
    if not body or len(body) < MIN_CHARS:
        _, fb_body, fb_date = extract_meta_fallback(page, tz=tz)
        if fb_body and len(fb_body) >= MIN_CHARS and fb_date == candidate["published_date"]:
            body, pub_date = fb_body, fb_date
    if not body or len(body) < MIN_CHARS:
        return None
    if pub_date is not None and pub_date != candidate["published_date"]:
        return None
    if not _is_english(body):
        return None
    lowered = body.lower()
    if any(marker in lowered for marker in PAYWALL_MARKERS) and len(body) < 1200:
        return None
    return {
        "topic": candidate["topic"],
        "title": candidate["title"] or headline,
        "text": body,
        "url": candidate["url"],
        "published_date": candidate["published_date"],
    }


def _round_robin(buckets):
    queues = [list(b) for b in buckets if b]
    out = []
    while any(queues):
        for q in queues:
            if q:
                out.append(q.pop(0))
    return out


def _fetch_worldnewsapi(day):
    articles, seen = [], set()
    for topic, categories in TOPICS.items():
        found = _get({"categories": categories, "source-country": "in", "language": "en", "number": PER_TOPIC,
                      "earliest-publish-date": f"{day} 00:00:00", "latest-publish-date": f"{day} 23:59:59"})["news"]
        time.sleep(1.1)
        kept = 0
        for item in found:
            title, text = html.unescape(item["title"]), html.unescape(item.get("text") or "")
            if item["publish_date"][:10] != day or len(text) < MIN_CHARS or not _is_english(text) or title in seen:
                continue
            seen.add(title)
            kept += 1
            articles.append({"topic": topic, "title": title, "text": text,
                             "url": item["url"], "published_date": day})
        if not kept:
            raise SystemExit(f"No usable {topic} articles for {day}.")
    return articles


def _fetch_rss(day):
    articles, seen_titles, seen_urls = [], set(), set()
    tz = get_target_timezone()
    for topic, feeds in RSS_FEEDS.items():
        limit = PER_TOPIC_RSS[topic]
        buckets = []
        for source_name, feed_url in feeds:
            try:
                raw = _fetch_url(feed_url, timeout=15, retries=2)
                buckets.append(_parse_feed_items(raw, topic, source_name, day, tz=tz))
            except Exception as error:
                print(f"Warning: skipped RSS feed {feed_url} ({type(error).__name__}: {error})", file=sys.stderr)
        candidates = []
        for item in _round_robin(buckets):
            canon = _canonical_url(item["url"])
            title_key = re.sub(r"\s+", " ", item["title"].lower())
            if canon in seen_urls or title_key in seen_titles:
                continue
            seen_urls.add(canon)
            seen_titles.add(title_key)
            candidates.append(item)

        target_pool = candidates[: max(limit * 2, limit + 8)]
        kept = []
        with ThreadPoolExecutor(max_workers=6) as pool:
            futures = {pool.submit(_fetch_article_text, item): item for item in target_pool}
            fetched = {}
            for fut in as_completed(futures):
                try:
                    art = fut.result()
                    if art:
                        fetched[futures[fut]["url"]] = art
                except Exception:
                    continue
        for item in target_pool:
            art = fetched.get(item["url"])
            if art:
                kept.append(art)
                if len(kept) >= limit:
                    break
        if not kept:
            raise SystemExit(
                f"No usable {topic} articles for {day} ({'IST' if tz == IST else 'UTC'}) from RSS feeds. "
                "Try a more recent completed date or set WORLD_NEWS_API_KEY."
            )
        articles.extend(kept)
    return articles


def active_provider():
    load_env()
    provider = os.environ.get("NEWS_PROVIDER", "auto").strip().lower()
    if provider == "worldnewsapi":
        return "worldnewsapi"
    if provider == "rss":
        return "rss"
    if _get is not _DEFAULT_GET or os.environ.get("WORLD_NEWS_API_KEY"):
        return "worldnewsapi"
    return "rss"


def fetch_day(day):
    """Articles published on `day` (in NEWS_TIMEZONE, default UTC). Kept in memory only."""
    tz = get_target_timezone()
    if date.fromisoformat(day) >= datetime.now(tz).date():
        tz_label = "IST" if tz == IST else "UTC"
        raise SystemExit(f"{day} isn't over yet ({tz_label}), so its news is incomplete.")
    if active_provider() == "worldnewsapi":
        return _fetch_worldnewsapi(day)
    return _fetch_rss(day)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    provider = active_provider()
    arts = fetch_day(sys.argv[1])
    print(f"Provider: {provider} | Timezone: {'IST' if get_target_timezone() == IST else 'UTC'} | Total articles: {len(arts)}", file=sys.stderr)
    for a in arts:
        print(f"{a['topic']:16}{len(a['text']):6} chars  {a['title']}")
