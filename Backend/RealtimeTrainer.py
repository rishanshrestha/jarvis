"""
Real-Time AI Training & Knowledge Ingestion Engine for Jarvis
=============================================================
This module provides:
  - RealtimeDataCollector: Continuously scrapes live data from multiple sources
  - KnowledgeBase: SQLite-backed persistent dynamic knowledge store
  - ContextWindowManager: Smart rolling context window for LLM calls
  - RealtimeFinetuner: Collects conversation pairs and creates fine-tuning datasets
  - TrainingMetrics: Live metrics for the GUI training panel
"""
import os
import sys
import json
import time
import sqlite3
import hashlib
import datetime
import threading
import requests
from typing import List, Dict, Optional
from bs4 import BeautifulSoup
from dotenv import dotenv_values

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# ─────────────────────────────────────────────────────────────────────────────
# Paths & Config
# ─────────────────────────────────────────────────────────────────────────────
BASE_DIR   = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV_PATH   = os.path.join(BASE_DIR, ".env")
env_vars   = dotenv_values(ENV_PATH)

DATA_DIR     = os.path.join(BASE_DIR, "Data")
KB_PATH      = os.path.join(DATA_DIR, "KnowledgeBase.db")
FTDATA_PATH  = os.path.join(DATA_DIR, "FineTuneDataset.jsonl")
METRICS_PATH = os.path.join(DATA_DIR, "TrainingMetrics.json")
os.makedirs(DATA_DIR, exist_ok=True)

Username      = env_vars.get("Username", "User") or "User"
Assistantname = env_vars.get("Assistantname", "Jarvis") or "Jarvis"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}

# ─────────────────────────────────────────────────────────────────────────────
# 1. Knowledge Base (SQLite)
# ─────────────────────────────────────────────────────────────────────────────
class KnowledgeBase:
    """SQLite-backed persistent dynamic knowledge store."""
    def __init__(self, db_path: str = KB_PATH):
        self.db_path = db_path
        self._lock = threading.Lock()
        self._init_db()

    def _conn(self):
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        with self._lock, self._conn() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS knowledge (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    category TEXT NOT NULL,
                    title TEXT,
                    content TEXT NOT NULL,
                    source TEXT,
                    lang TEXT DEFAULT 'en',
                    importance REAL DEFAULT 1.0,
                    hash TEXT UNIQUE,
                    created_at TEXT DEFAULT (datetime('now'))
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS conversations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_input TEXT NOT NULL,
                    assistant_output TEXT NOT NULL,
                    route TEXT,
                    model_used TEXT,
                    quality_score REAL DEFAULT 1.0,
                    created_at TEXT DEFAULT (datetime('now'))
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_cat ON knowledge(category)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_created ON knowledge(created_at)")
            conn.commit()

    def add_knowledge(self, category: str, content: str, title: str = "",
                      source: str = "", lang: str = "en", importance: float = 1.0) -> bool:
        h = hashlib.sha256(content.encode("utf-8")).hexdigest()[:20]
        try:
            with self._lock, self._conn() as conn:
                conn.execute(
                    "INSERT OR IGNORE INTO knowledge "
                    "(category, title, content, source, lang, importance, hash) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (category, title, content[:2000], source, lang, importance, h)
                )
                conn.commit()
            return True
        except Exception as e:
            print(f"[KB.add_knowledge] {e}")
            return False

    def add_conversation(self, user_input: str, assistant_output: str,
                         route: str = "general", model_used: str = "", quality: float = 1.0):
        try:
            with self._lock, self._conn() as conn:
                conn.execute(
                    "INSERT INTO conversations "
                    "(user_input, assistant_output, route, model_used, quality_score) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (user_input[:1000], assistant_output[:3000], route, model_used, quality)
                )
                conn.commit()
        except Exception as e:
            print(f"[KB.add_conversation] {e}")

    def search(self, query: str, category: str = "", limit: int = 5) -> List[Dict]:
        try:
            words = query.lower().split()[:5]
            clauses = " OR ".join(
                ["(LOWER(content) LIKE ? OR LOWER(title) LIKE ?)"] * len(words)
            )
            sql = f"SELECT * FROM knowledge WHERE {clauses}"
            if category:
                sql += f" AND category='{category}'"
            sql += f" ORDER BY importance DESC, created_at DESC LIMIT {limit}"
            params = []
            for w in words:
                params += [f"%{w}%", f"%{w}%"]
            with self._conn() as conn:
                rows = conn.execute(sql, params).fetchall()
            return [dict(r) for r in rows]
        except Exception:
            return []

    def get_recent(self, category: str = "", limit: int = 10) -> List[Dict]:
        try:
            if category:
                sql = "SELECT * FROM knowledge WHERE category=? ORDER BY created_at DESC LIMIT ?"
                params = (category, limit)
            else:
                sql = "SELECT * FROM knowledge ORDER BY created_at DESC LIMIT ?"
                params = (limit,)
            with self._conn() as conn:
                rows = conn.execute(sql, params).fetchall()
            return [dict(r) for r in rows]
        except Exception:
            return []

    def get_stats(self) -> Dict:
        try:
            with self._conn() as conn:
                total = conn.execute("SELECT COUNT(*) FROM knowledge").fetchone()[0]
                convs = conn.execute("SELECT COUNT(*) FROM conversations").fetchone()[0]
                cats  = conn.execute(
                    "SELECT category, COUNT(*) as cnt FROM knowledge GROUP BY category ORDER BY cnt DESC"
                ).fetchall()
            return {
                "total_knowledge_items": total,
                "total_conversations": convs,
                "categories": {r["category"]: r["cnt"] for r in cats},
            }
        except Exception:
            return {"total_knowledge_items": 0, "total_conversations": 0, "categories": {}}

    def get_context_for_query(self, query: str, max_chars: int = 600) -> str:
        results = self.search(query, limit=4)
        if not results:
            return ""
        lines = [
            f"[{r['category'].upper()}] {r.get('title') or ''}: {r['content'][:200]}"
            for r in results
        ]
        return "\n".join(lines)[:max_chars]


# ─────────────────────────────────────────────────────────────────────────────
# 2. Real-Time Data Collector
# ─────────────────────────────────────────────────────────────────────────────
class RealtimeDataCollector:
    """Continuously scrapes live data and feeds it into the Knowledge Base."""
    def __init__(self, kb: KnowledgeBase):
        self.kb = kb
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self.items_ingested = 0
        self.last_run_time: Optional[str] = None
        self.status = "idle"
        self.current_source = ""

    def _fetch_hackernews(self) -> int:
        count = 0
        try:
            resp = requests.get(
                "https://hacker-news.firebaseio.com/v0/topstories.json", timeout=6
            )
            ids = resp.json()[:20]
            for item_id in ids[:10]:
                try:
                    item = requests.get(
                        f"https://hacker-news.firebaseio.com/v0/item/{item_id}.json", timeout=4
                    ).json()
                    title = item.get("title", "")
                    url   = item.get("url", "")
                    score = item.get("score", 0)
                    if title and len(title) > 10:
                        importance = min(2.0, 1.0 + score / 500.0)
                        self.kb.add_knowledge(
                            category="tech_news",
                            title=title,
                            content=f"{title}. Score: {score}. URL: {url}",
                            source="HackerNews",
                            importance=importance
                        )
                        count += 1
                except Exception:
                    continue
        except Exception:
            pass
        return count

    def _fetch_duckduckgo(self, topic: str, category: str, lang: str = "en") -> int:
        count = 0
        try:
            resp = requests.post(
                "https://lite.duckduckgo.com/lite/",
                data={"q": topic},
                headers=HEADERS,
                timeout=6
            )
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.text, "html.parser")
                snippets = [
                    td.get_text(separator=" ").strip()
                    for td in soup.select(".result-snippet")
                    if td.get_text().strip()
                ]
                titles = [
                    a.get_text().strip()
                    for a in soup.select(".result-link")
                    if a.get_text().strip()
                ]
                for i, snip in enumerate(snippets[:5]):
                    title = titles[i] if i < len(titles) else topic
                    if len(snip) > 30:
                        self.kb.add_knowledge(
                            category=category,
                            title=title[:120],
                            content=snip[:500],
                            source=f"DDG:{topic[:40]}",
                            lang=lang
                        )
                        count += 1
        except Exception:
            pass
        return count

    def _fetch_wikipedia(self, topic: str, lang: str = "en") -> int:
        try:
            wiki_lang = "ne" if lang == "ne" else "en"
            resp = requests.get(
                f"https://{wiki_lang}.wikipedia.org/api/rest_v1/page/summary/"
                f"{topic.replace(' ', '_')}",
                headers=HEADERS, timeout=6
            )
            if resp.status_code == 200:
                data = resp.json()
                summary = data.get("extract", "")
                title   = data.get("title", topic)
                if summary and len(summary) > 80:
                    self.kb.add_knowledge(
                        category="wikipedia",
                        title=title,
                        content=summary[:800],
                        source=f"Wikipedia:{wiki_lang}",
                        lang=lang,
                        importance=1.5
                    )
                    return 1
        except Exception:
            pass
        return 0

    def _fetch_crypto(self) -> int:
        try:
            resp = requests.get(
                "https://api.coingecko.com/api/v3/simple/price"
                "?ids=bitcoin,ethereum,bnb,solana&vs_currencies=usd&include_24hr_change=true",
                headers=HEADERS, timeout=5
            )
            if resp.status_code == 200:
                data = resp.json()
                lines = []
                for coin, info in data.items():
                    price  = info.get("usd", "N/A")
                    change = info.get("usd_24h_change", 0.0) or 0.0
                    arrow  = "↑" if change >= 0 else "↓"
                    lines.append(f"{coin.upper()}: ${price:,} {arrow}{abs(change):.2f}%")
                self.kb.add_knowledge(
                    category="market_data",
                    title="Live Crypto Prices",
                    content="Live Crypto: " + " | ".join(lines),
                    source="CoinGecko",
                    importance=1.8
                )
                return 1
        except Exception:
            pass
        return 0

    def _fetch_nepal_rss(self) -> int:
        """Fetch Nepal news from Setopati and Ratopati RSS feeds."""
        count = 0
        rss_feeds = [
            ("https://www.setopati.com/rss.xml",  "setopati"),
            ("https://ratopati.com/rss",           "ratopati"),
            ("https://ekantipur.com/rss",           "ekantipur"),
        ]
        for url, src in rss_feeds:
            try:
                resp = requests.get(url, headers=HEADERS, timeout=6)
                if resp.status_code == 200:
                    soup = BeautifulSoup(resp.content, "xml")
                    for item in soup.find_all("item")[:8]:
                        title   = (item.find("title")       or {}).get_text("").strip()
                        desc    = (item.find("description") or {}).get_text("").strip()
                        content = f"{title}. {desc[:300]}" if desc else title
                        if title and len(title) > 8:
                            self.kb.add_knowledge(
                                category="nepal_news",
                                title=title[:120],
                                content=content[:500],
                                source=src,
                                lang="ne",
                                importance=1.6
                            )
                            count += 1
            except Exception:
                continue
        return count

    def _fetch_ai_research_2026(self) -> int:
        """Fetch latest AI/LLM research and model news for 2026-2027."""
        count = 0
        ai_topics = [
            "llama 4 meta AI 2025 2026",
            "gemini 2.5 google AI 2025 2026",
            "gpt-5 openai 2025 2026",
            "deepseek r2 2026 AI model",
            "mistral AI 2025 2026 models",
            "qwen3 alibaba 2025 AI",
            "AI agents autonomous 2026",
            "nepal AI technology 2026",
        ]
        for topic in ai_topics[:5]:
            try:
                resp = requests.post(
                    "https://lite.duckduckgo.com/lite/",
                    data={"q": topic},
                    headers=HEADERS, timeout=6
                )
                if resp.status_code == 200:
                    soup = BeautifulSoup(resp.text, "html.parser")
                    snippets = [
                        td.get_text(separator=" ").strip()
                        for td in soup.select(".result-snippet") if td.get_text().strip()
                    ]
                    titles = [
                        a.get_text().strip()
                        for a in soup.select(".result-link") if a.get_text().strip()
                    ]
                    for i, snip in enumerate(snippets[:3]):
                        title = titles[i] if i < len(titles) else topic
                        if len(snip) > 30:
                            self.kb.add_knowledge(
                                category="ai_research",
                                title=title[:120],
                                content=snip[:500],
                                source=f"AI2026:{topic[:30]}",
                                importance=1.8
                            )
                            count += 1
            except Exception:
                continue
        return count

    def run_collection_cycle(self) -> int:
        total = 0
        sources = [
            ("HackerNews",         lambda: self._fetch_hackernews()),
            ("AI Research 2026",   lambda: self._fetch_ai_research_2026()),
            ("Nepal RSS Feeds",    lambda: self._fetch_nepal_rss()),
            ("Nepal News DDG",     lambda: self._fetch_duckduckgo(
                "nepal news today 2026", "nepal_news", lang="ne")),
            ("Global Tech DDG",    lambda: self._fetch_duckduckgo(
                "AI technology news 2026 2027", "tech_news")),
            ("Nepal Economy",      lambda: self._fetch_duckduckgo(
                "nepal economy business 2026", "nepal_economy", lang="ne")),
            ("Crypto/Markets",     lambda: self._fetch_crypto()),
            ("Wikipedia AI",       lambda: self._fetch_wikipedia("Artificial intelligence")),
            ("Wikipedia Llama4",   lambda: self._fetch_wikipedia("Llama (language model)")),
            ("Wikipedia Nepal",    lambda: self._fetch_wikipedia("Nepal")),
            ("Wikipedia Kathmandu",lambda: self._fetch_wikipedia("Kathmandu")),
        ]
        for name, fn in sources:
            if self._stop_event.is_set():
                break
            self.current_source = name
            try:
                n = fn()
                total += n
            except Exception as e:
                print(f"[Collector:{name}] {e}")
        self.items_ingested += total
        self.last_run_time = datetime.datetime.now().strftime("%H:%M:%S")
        self.current_source = ""
        _update_metrics(self)
        return total

    def start_background(self, interval_seconds: int = 300):
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self.status = "running"

        def _loop():
            while not self._stop_event.is_set():
                try:
                    self.status = "collecting"
                    n = self.run_collection_cycle()
                    self.status = "idle"
                    print(f"[Collector] Cycle done. +{n} items (total: {self.items_ingested})")
                except Exception as e:
                    self.status = "error"
                    print(f"[Collector] Loop error: {e}")
                for _ in range(interval_seconds * 2):
                    if self._stop_event.is_set():
                        break
                    time.sleep(0.5)
            self.status = "stopped"

        self._thread = threading.Thread(target=_loop, daemon=True, name="RealtimeCollector")
        self._thread.start()
        print("[RealtimeCollector] Background collection started.")

    def stop(self):
        self._stop_event.set()


# ─────────────────────────────────────────────────────────────────────────────
# 3. Fine-Tuner Dataset Builder
# ─────────────────────────────────────────────────────────────────────────────
class RealtimeFinetuner:
    """Collects Q&A pairs from every Jarvis interaction for fine-tuning."""
    def __init__(self, kb: KnowledgeBase, dataset_path: str = FTDATA_PATH):
        self.kb = kb
        self.dataset_path = dataset_path
        self.pairs_collected = self._count_existing()

    def _count_existing(self) -> int:
        try:
            if os.path.exists(self.dataset_path):
                with open(self.dataset_path, "r", encoding="utf-8") as f:
                    return sum(1 for line in f if line.strip())
        except Exception:
            pass
        return 0

    def add_pair(self, user_input: str, assistant_output: str,
                 system_prompt: str = "", route: str = "general",
                 model: str = "", quality: float = 1.0):
        if not user_input.strip() or not assistant_output.strip():
            return
        if len(assistant_output) < 20:
            return

        pair = {
            "messages": [
                {
                    "role": "system",
                    "content": system_prompt or (
                        f"You are {Assistantname}, a brilliant multilingual AI assistant "
                        "fluent in English and Nepali."
                    )
                },
                {"role": "user",      "content": user_input[:800]},
                {"role": "assistant", "content": assistant_output[:2000]}
            ],
            "metadata": {
                "route": route,
                "model": model,
                "quality": quality,
                "timestamp": datetime.datetime.now().isoformat()
            }
        }

        try:
            with open(self.dataset_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(pair, ensure_ascii=False) + "\n")
            self.pairs_collected += 1
        except Exception as e:
            print(f"[Finetuner] {e}")

        self.kb.add_conversation(
            user_input=user_input,
            assistant_output=assistant_output,
            route=route, model_used=model, quality=quality
        )

    def get_stats(self) -> Dict:
        size_kb = 0
        try:
            if os.path.exists(self.dataset_path):
                size_kb = os.path.getsize(self.dataset_path) // 1024
        except Exception:
            pass
        return {
            "pairs_collected": self.pairs_collected,
            "dataset_size_kb": size_kb,
        }


# ─────────────────────────────────────────────────────────────────────────────
# 4. Context Window Manager
# ─────────────────────────────────────────────────────────────────────────────
class ContextWindowManager:
    """Builds rich context windows for LLM calls from KB + live data."""
    def __init__(self, kb: KnowledgeBase, max_context_chars: int = 1200):
        self.kb = kb
        self.max_context_chars = max_context_chars

    def build_context(self, query: str) -> str:
        sections = []
        kb_results = self.kb.search(query, limit=3)
        if kb_results:
            lines = [
                f"  [{r['category']}] {r.get('title','')}: {r['content'][:180].replace(chr(10),' ')}"
                for r in kb_results
            ]
            sections.append("RELEVANT KNOWLEDGE:\n" + "\n".join(lines))
        for cat in ["market_data", "tech_news", "nepal_news"]:
            recent = self.kb.get_recent(category=cat, limit=2)
            if recent:
                lines = [
                    f"  - {r.get('title','')}: {r['content'][:100]}"
                    for r in recent
                ]
                sections.append(f"LIVE {cat.upper()}:\n" + "\n".join(lines))
        ctx = "\n\n".join(sections)
        return ctx[:self.max_context_chars]


# ─────────────────────────────────────────────────────────────────────────────
# 5. Metrics I/O
# ─────────────────────────────────────────────────────────────────────────────
def _update_metrics(collector: "RealtimeDataCollector"):
    try:
        existing = {}
        if os.path.exists(METRICS_PATH):
            with open(METRICS_PATH, "r", encoding="utf-8") as f:
                existing = json.load(f)
        existing.update({
            "collector_status":  collector.status,
            "items_ingested":    collector.items_ingested,
            "last_run_time":     collector.last_run_time,
            "current_source":    collector.current_source,
            "updated_at":        datetime.datetime.now().strftime("%H:%M:%S")
        })
        with open(METRICS_PATH, "w", encoding="utf-8") as f:
            json.dump(existing, f, indent=2, ensure_ascii=False)
    except Exception:
        pass


def read_metrics() -> Dict:
    try:
        if os.path.exists(METRICS_PATH):
            with open(METRICS_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return {}


def write_metric(key: str, value):
    try:
        existing = {}
        if os.path.exists(METRICS_PATH):
            with open(METRICS_PATH, "r", encoding="utf-8") as f:
                existing = json.load(f)
        existing[key] = value
        with open(METRICS_PATH, "w", encoding="utf-8") as f:
            json.dump(existing, f, indent=2, ensure_ascii=False)
    except Exception:
        pass


# ─────────────────────────────────────────────────────────────────────────────
# 6. Global Singletons
# ─────────────────────────────────────────────────────────────────────────────
knowledge_base  = KnowledgeBase()
data_collector  = RealtimeDataCollector(knowledge_base)
finetuner       = RealtimeFinetuner(knowledge_base)
context_manager = ContextWindowManager(knowledge_base)


def start_realtime_training(interval_seconds: int = 180):
    """Start background data collection. Call once at startup."""
    data_collector.start_background(interval_seconds=interval_seconds)
    threading.Thread(
        target=data_collector.run_collection_cycle,
        daemon=True, name="InitialCollection"
    ).start()
    print(f"[RealtimeTrainer] Pipeline started. Interval: {interval_seconds}s")


def get_training_status() -> Dict:
    """Get full training status for GUI display."""
    kb_stats = knowledge_base.get_stats()
    ft_stats = finetuner.get_stats()
    return {
        "knowledge_items":   kb_stats.get("total_knowledge_items", 0),
        "conversations":     kb_stats.get("total_conversations", 0),
        "categories":        kb_stats.get("categories", {}),
        "ft_pairs":          ft_stats.get("pairs_collected", 0),
        "ft_size_kb":        ft_stats.get("dataset_size_kb", 0),
        "collector_status":  data_collector.status,
        "items_ingested":    data_collector.items_ingested,
        "last_run":          data_collector.last_run_time or "Never",
        "current_source":    data_collector.current_source,
    }


if __name__ == "__main__":
    print("[RealtimeTrainer] Test run starting...")
    start_realtime_training(interval_seconds=30)
    time.sleep(45)
    status = get_training_status()
    print(json.dumps(status, indent=2, ensure_ascii=False))
