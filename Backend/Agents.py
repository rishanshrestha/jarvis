"""
Jarvis Multi-Agent Orchestration System
========================================
Agents (2026-2027 Edition):
  1. MemoryAgent        - Episodic user memory
  2. TrendsAgent        - Real-time trends intelligence (HN, DuckDuckGo, Nepal)
  3. CoderAgent         - Code generation
  4. ResearchAgent      - Deep-dive web research with KB enrichment
  5. NepalNewsAgent     - Dedicated Nepal news & local intelligence
  6. ForecastAgent      - AI/Tech/Economic forecasting for 2027+
  7. AgentOrchestrator  - Routes queries to correct agent, enriches with live KB context
"""
import os
import sys
import json
import time
import datetime
import requests
from bs4 import BeautifulSoup
from dotenv import dotenv_values
from Backend.AIProvider import (
    AIProviderError,
    GROQ_MODEL,
    generate_text,
)

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

try:
    from Backend.nepal_knowledge import (
        get_system_prompt_grounding,
        get_nepal_context,
        get_nepal_leadership_summary,
        CURRENT_LEADERSHIP,
    )
except ImportError:
    from nepal_knowledge import (
        get_system_prompt_grounding,
        get_nepal_context,
        get_nepal_leadership_summary,
        CURRENT_LEADERSHIP,
    )

# ─────────────────────────────────────────────────────────────────────────────
# Paths & Environment
# ─────────────────────────────────────────────────────────────────────────────
BASE_DIR  = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV_PATH  = os.path.join(BASE_DIR, ".env")
env_vars  = dotenv_values(ENV_PATH)

Username      = env_vars.get("Username", "User") or "User"
Assistantname = env_vars.get("Assistantname", "Jarvis") or "Jarvis"

# ─────────────────────────────────────────────────────────────────────────────
# Confirmed-available Groq models (verified Oct 2026)
# ─────────────────────────────────────────────────────────────────────────────
TRENDING_GROQ_MODELS = [GROQ_MODEL]

DATA_DIR       = os.path.join(BASE_DIR, "Data")
MEMORY_FILE    = os.path.join(DATA_DIR, "AgentMemory.json")
TRENDS_CACHE   = os.path.join(DATA_DIR, "TrendsCache.json")
LANG_FILE      = os.path.join(BASE_DIR, "Frontend", "Files", "Language.data")
os.makedirs(DATA_DIR, exist_ok=True)

def get_agent_language_mandate() -> str:
    """Read selected language and return strict language instruction if specified."""
    try:
        if os.path.exists(LANG_FILE):
            with open(LANG_FILE, "r", encoding="utf-8") as f:
                val = f.read().strip().lower()
                if val in ["ne", "nepali"]:
                    return "STRICT LANGUAGE MANDATE: The user has selected NEPALI. You MUST generate your response and summaries COMPLETELY in NEPALI (नेपाली भाषा, Devanagari script). Do not output in English."
                elif val in ["hi", "hindi"]:
                    return "STRICT LANGUAGE MANDATE: The user has selected HINDI. You MUST generate your response and summaries COMPLETELY in HINDI (हिन्दी भाषा, Devanagari script). Do not output in English."
                elif val in ["en", "english"]:
                    return "STRICT LANGUAGE MANDATE: The user has selected ENGLISH. You MUST generate your response and summaries completely in English."
                elif val in ["es", "spanish"]:
                    return "STRICT LANGUAGE MANDATE: The user has selected SPANISH. You MUST generate your response in Spanish."
                elif val in ["fr", "french"]:
                    return "STRICT LANGUAGE MANDATE: The user has selected FRENCH. You MUST generate your response in French."
                elif val in ["de", "german"]:
                    return "STRICT LANGUAGE MANDATE: The user has selected GERMAN. You MUST generate your response in German."
                elif val in ["ja", "japanese"]:
                    return "STRICT LANGUAGE MANDATE: The user has selected JAPANESE. You MUST generate your response in Japanese."
    except Exception:
        pass
    return ""

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    )
}

# Import the realtime trainer (KB + finetuner + context_manager)
try:
    from Backend.RealtimeTrainer import (
        knowledge_base, context_manager, finetuner, get_training_status
    )
    TRAINER_AVAILABLE = True
except ImportError:
    try:
        from RealtimeTrainer import (
            knowledge_base, context_manager, finetuner, get_training_status
        )
        TRAINER_AVAILABLE = True
    except ImportError:
        TRAINER_AVAILABLE = False
        print("[Agents] RealtimeTrainer not available - running without KB enrichment.")


# ─────────────────────────────────────────────────────────────────────────────
# Agent Result
# ─────────────────────────────────────────────────────────────────────────────
class AgentResult:
    def __init__(self, agent_name: str, model_used: str, output: str,
                 thoughts: list = None, metadata: dict = None):
        self.agent_name = agent_name
        self.model_used = model_used
        self.output     = output
        self.thoughts   = thoughts or []
        self.metadata   = metadata or {}

    def to_dict(self):
        return {
            "agent_name": self.agent_name,
            "model_used": self.model_used,
            "output":     self.output,
            "thoughts":   self.thoughts,
            "metadata":   self.metadata,
        }


# ─────────────────────────────────────────────────────────────────────────────
# 1. Memory Agent
# ─────────────────────────────────────────────────────────────────────────────
class MemoryAgent:
    """Manages short-term and persistent episodic memory for Jarvis."""
    def __init__(self):
        self.memory = self._load()

    def _load(self):
        if os.path.exists(MEMORY_FILE):
            try:
                with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {"user_profile": {"name": Username}, "known_facts": [], "history_snippets": []}

    def save(self):
        try:
            with open(MEMORY_FILE, "w", encoding="utf-8") as f:
                json.dump(self.memory, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"[MemoryAgent] Save error: {e}")

    def add_fact(self, fact: str):
        if fact and fact not in self.memory["known_facts"]:
            self.memory["known_facts"].append(fact)
            if len(self.memory["known_facts"]) > 60:
                self.memory["known_facts"] = self.memory["known_facts"][-60:]
            self.save()

    def get_context_prompt(self) -> str:
        facts = self.memory.get("known_facts", [])[-5:]
        if facts:
            return "Known User Context:\n" + "\n".join(f"- {f}" for f in facts)
        return ""


# ─────────────────────────────────────────────────────────────────────────────
# 2. Trends Intelligence Agent
# ─────────────────────────────────────────────────────────────────────────────
class TrendsAgent:
    """Real-time Trends Intelligence Engine."""
    def __init__(self):
        pass

    def fetch_ai_trends(self) -> list:
        trends = []
        try:
            hn = requests.get(
                "https://hacker-news.firebaseio.com/v0/topstories.json", timeout=5
            )
            if hn.status_code == 200:
                for item_id in hn.json()[:15][:8]:
                    try:
                        item = requests.get(
                            f"https://hacker-news.firebaseio.com/v0/item/{item_id}.json", timeout=3
                        ).json()
                        t = item.get("title", "")
                        if t:
                            trends.append(f"🔥 Tech/AI: {t}")
                    except Exception:
                        continue
        except Exception:
            pass
        try:
            resp = requests.post(
                "https://lite.duckduckgo.com/lite/",
                data={"q": "trending AI artificial intelligence models news today"},
                headers=HEADERS, timeout=5
            )
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.text, "html.parser")
                for td in soup.select(".result-link")[:4]:
                    t = td.get_text().strip()
                    if t:
                        trends.append(f"🤖 AI Frontier: {t}")
        except Exception:
            pass
        return trends[:8]

    def fetch_nepal_trends(self) -> list:
        trends = []
        try:
            resp = requests.post(
                "https://lite.duckduckgo.com/lite/",
                data={"q": "nepal breaking news trending today kathmandu"},
                headers=HEADERS, timeout=5
            )
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.text, "html.parser")
                for td in soup.select(".result-link")[:5]:
                    t = td.get_text().strip()
                    if t:
                        trends.append(f"🇳🇵 Nepal Trend: {t}")
        except Exception:
            pass
        return trends[:5]

    def fetch_market_trends(self) -> list:
        trends = []
        try:
            resp = requests.get(
                "https://api.coingecko.com/api/v3/simple/price"
                "?ids=bitcoin,ethereum,bnb,solana&vs_currencies=usd&include_24hr_change=true",
                headers=HEADERS, timeout=5
            )
            if resp.status_code == 200:
                data = resp.json()
                for coin, info in data.items():
                    price  = info.get("usd", "N/A")
                    change = info.get("usd_24h_change") or 0.0
                    arrow  = "↑" if change >= 0 else "↓"
                    trends.append(
                        f"📈 {coin.upper()}: ${price:,} {arrow}{abs(change):.2f}%"
                    )
        except Exception:
            pass
        return trends[:4]

    def get_all_trends(self) -> dict:
        data = {
            "timestamp":     datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "ai_trends":     self.fetch_ai_trends(),
            "nepal_trends":  self.fetch_nepal_trends(),
            "market_trends": self.fetch_market_trends(),
        }
        try:
            with open(TRENDS_CACHE, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception:
            pass
        return data

    def analyze_trends(self, query: str = "current trends") -> AgentResult:
        thoughts = ["Scanning real-time intelligence feeds...", "Aggregating trending signals..."]
        all_trends = self.get_all_trends()

        context_lines = []
        for cat, items in all_trends.items():
            if cat == "timestamp":
                continue
            context_lines.append(f"[{cat.upper()}]")
            for it in items:
                context_lines.append(f"- {it}")

        # Also enrich from KB
        kb_ctx = ""
        if TRAINER_AVAILABLE:
            kb_ctx = context_manager.build_context(query)

        context_str = "\n".join(context_lines)
        if kb_ctx:
            context_str = f"LIVE FEEDS:\n{context_str}\n\nKNOWLEDGE BASE:\n{kb_ctx}"

        thoughts.append("Synthesizing actionable trends report...")

        system_prompt = f"""You are the Trends Intelligence Agent for {Assistantname}.
Provide an exciting, high-energy, accurate summary of what is currently trending.
Highlight:
1. 🚀 Top AI & Frontier Model Breakthroughs
2. 🇳🇵 Nepal Headlines (if relevant)
3. 🌐 Global Tech & Markets
Support English and Nepali naturally. Be crisp, structured, with bullets and emojis.
"""
        lang_mandate = get_agent_language_mandate()
        if lang_mandate:
            system_prompt += f"\n\n{lang_mandate}"
        model_name   = GROQ_MODEL
        output_text  = ""

        try:
            response = generate_text(
                [
                    {"role": "system", "content": system_prompt},
                    {"role": "system", "content": f"Live Signals:\n{context_str}"},
                    {"role": "user", "content": query},
                ],
                max_tokens=700,
                temperature=0.7,
            )
            output_text = response.text
            model_name = response.model
        except AIProviderError:
            pass

        if not output_text:
            output_text = "Top Trending Now:\n" + "\n".join(context_lines[:10])

        thoughts.append(f"Compiled with {model_name}")

        # Feed to KB
        if TRAINER_AVAILABLE:
            knowledge_base.add_knowledge(
                category="ai_research",
                title=f"Trends Report {datetime.datetime.now().strftime('%Y-%m-%d')}",
                content=output_text[:800],
                source="TrendsAgent"
            )
            finetuner.add_pair(
                user_input=query,
                assistant_output=output_text,
                route="trends", model=model_name
            )

        return AgentResult(
            agent_name="Trends Intelligence Agent",
            model_used=model_name,
            output=output_text.strip(),
            thoughts=thoughts,
            metadata={"trends_data": all_trends}
        )


# ─────────────────────────────────────────────────────────────────────────────
# 3. Coder & Computation Agent
# ─────────────────────────────────────────────────────────────────────────────
class CoderAgent:
    """Generates Python code without executing model output."""
    def __init__(self):
        pass

    def solve_or_code(self, task_query: str) -> AgentResult:
        thoughts   = ["Analysing computational task...", "Generating Python code..."]
        model_name = GROQ_MODEL

        # Enrich with KB context
        kb_hint = ""
        if TRAINER_AVAILABLE:
            kb_hint = context_manager.build_context(task_query)

        system_prompt = """You are the Coder & Computation Agent.
Generate clean, runnable Python code to solve the user's task.
Print output with print(). Return ONLY the python code inside ```python ``` block."""

        if kb_hint:
            system_prompt += f"\n\nRelevant Context:\n{kb_hint}"

        code_to_run = ""
        try:
            response = generate_text(
                [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": task_query},
                ],
                max_tokens=500,
                temperature=0.2,
            )
            code_to_run = response.text
            model_name = response.model
        except AIProviderError:
            pass

        if "```" in code_to_run:
            thoughts.append("Generated code was not executed.")
            final_output = (
                f"Generated Code:\n{code_to_run}\n\n"
                "Review this code before running it."
            )
        else:
            final_output = code_to_run or "Unable to generate code for this task."

        if TRAINER_AVAILABLE:
            finetuner.add_pair(
                user_input=task_query,
                assistant_output=final_output,
                route="coder", model=model_name
            )

        return AgentResult(
            agent_name="Coder & Computation Agent",
            model_used=model_name,
            output=final_output.strip(),
            thoughts=thoughts,
            metadata={"code": code_to_run}
        )


# ─────────────────────────────────────────────────────────────────────────────
# 4. Research Agent (NEW - Deep Web Research + KB Indexing)
# ─────────────────────────────────────────────────────────────────────────────
class ResearchAgent:
    """
    Deep-dive web research agent.
    Searches DuckDuckGo, fetches Wikipedia summaries, indexes results into KB,
    then synthesizes a comprehensive report using frontier models.
    """
    def __init__(self):
        pass

    def _ddg_search(self, query: str, max_results: int = 5) -> list:
        results = []
        try:
            resp = requests.post(
                "https://lite.duckduckgo.com/lite/",
                data={"q": query},
                headers=HEADERS,
                timeout=7
            )
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.text, "html.parser")
                snippets = [td.get_text(separator=" ").strip()
                            for td in soup.select(".result-snippet") if td.get_text().strip()]
                titles   = [a.get_text().strip()
                            for a in soup.select(".result-link")  if a.get_text().strip()]
                for i, snip in enumerate(snippets[:max_results]):
                    t = titles[i] if i < len(titles) else query
                    results.append({"title": t, "snippet": snip})
        except Exception:
            pass
        return results

    def _wiki_search(self, query: str) -> str:
        try:
            resp = requests.get(
                f"https://en.wikipedia.org/api/rest_v1/page/summary/{query.replace(' ', '_')}",
                headers=HEADERS, timeout=6
            )
            if resp.status_code == 200:
                data = resp.json()
                return data.get("extract", "")[:600]
        except Exception:
            pass
        return ""

    def research(self, query: str) -> AgentResult:
        thoughts = [
            f"Initiating deep research on: '{query}'",
            "Querying DuckDuckGo live search...",
        ]

        web_results = self._ddg_search(query, max_results=6)
        thoughts.append(f"Retrieved {len(web_results)} web sources.")

        wiki_summary = self._wiki_search(query)
        if wiki_summary:
            thoughts.append("Wikipedia summary fetched.")

        # Index all into KB
        if TRAINER_AVAILABLE:
            for r in web_results:
                knowledge_base.add_knowledge(
                    category="research",
                    title=r["title"][:120],
                    content=r["snippet"][:500],
                    source=f"DDG:{query[:40]}"
                )
            if wiki_summary:
                knowledge_base.add_knowledge(
                    category="wikipedia",
                    title=query,
                    content=wiki_summary,
                    source="Wikipedia",
                    importance=1.5
                )
            thoughts.append("Research indexed into Knowledge Base.")

        # Build context for LLM
        web_context = "\n".join(
            [f"[{i+1}] {r['title']}: {r['snippet'][:200]}" for i, r in enumerate(web_results)]
        )
        if wiki_summary:
            web_context = f"Wikipedia Summary:\n{wiki_summary}\n\nWeb Sources:\n{web_context}"

        system_prompt = f"""You are the Deep Research Agent for {Assistantname}.
Synthesize a comprehensive, well-structured research report based on the web sources provided.
Format with clear headings, bullet points, and emojis where appropriate.
Be accurate, insightful, and highlight key findings. Support English and Nepali."""

        lang_mandate = get_agent_language_mandate()
        if lang_mandate:
            system_prompt += f"\n\n{lang_mandate}"

        model_name  = GROQ_MODEL
        output_text = ""

        try:
            response = generate_text(
                [
                    {"role": "system", "content": system_prompt},
                    {"role": "system", "content": f"Research Sources:\n{web_context}"},
                    {"role": "user", "content": f"Research topic: {query}"},
                ],
                max_tokens=800,
                temperature=0.6,
            )
            output_text = response.text
            model_name = response.model
        except AIProviderError:
            pass

        if not output_text:
            output_text = f"Research Results for '{query}':\n\n" + web_context[:600]

        thoughts.append(f"Report compiled with {model_name}.")

        if TRAINER_AVAILABLE:
            finetuner.add_pair(
                user_input=query,
                assistant_output=output_text,
                route="research", model=model_name, quality=1.5
            )

        return AgentResult(
            agent_name="Deep Research Agent",
            model_used=model_name,
            output=output_text.strip(),
            thoughts=thoughts,
            metadata={"web_results": web_results, "wiki": wiki_summary}
        )


# ─────────────────────────────────────────────────────────────────────────────
# 5. Nepal News Agent (NEW — Dedicated Nepal Intelligence)
# ─────────────────────────────────────────────────────────────────────────────
class NepalNewsAgent:
    """
    Dedicated agent for Nepal-specific news, politics, economy, culture.
    Sources: DDG Nepal search, Wikipedia Nepal, OnlineKhabar headlines.
    """

    NEPAL_SOURCES = [
        ("nepal latest news today 2026", "nepal_news"),
        ("kathmandu economics business nepal 2026", "nepal_economy"),
        ("nepal government politics parliament 2026", "nepal_politics"),
        ("nepse stock market nepal", "nepal_finance"),
        ("nepal technology startups AI 2026", "nepal_tech"),
    ]

    def _fetch_onlinekhabar(self) -> list:
        """Try to grab headlines from OnlineKhabar (Nepali online news)."""
        headlines = []
        try:
            resp = requests.get(
                "https://www.onlinekhabar.com/",
                headers=HEADERS, timeout=6
            )
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.text, "html.parser")
                for tag in soup.select("h2, h3")[:10]:
                    t = tag.get_text().strip()
                    if t and len(t) > 10:
                        headlines.append(f"📰 OnlineKhabar: {t}")
        except Exception:
            pass
        return headlines[:5]

    def get_nepal_news(self, query: str = "nepal news today") -> AgentResult:
        thoughts = ["🇳🇵 Activating Nepal Intelligence Agent...", "Scanning Nepal news sources..."]
        all_items = []

        # Try OnlineKhabar first
        ok_headlines = self._fetch_onlinekhabar()
        all_items.extend(ok_headlines)
        if ok_headlines:
            thoughts.append(f"Fetched {len(ok_headlines)} OnlineKhabar headlines.")

        # DuckDuckGo Nepal queries
        for q, cat in self.NEPAL_SOURCES[:3]:
            try:
                resp = requests.post(
                    "https://lite.duckduckgo.com/lite/",
                    data={"q": q}, headers=HEADERS, timeout=6
                )
                if resp.status_code == 200:
                    soup = BeautifulSoup(resp.text, "html.parser")
                    for td in soup.select(".result-snippet")[:3]:
                        snip = td.get_text().strip()
                        if snip:
                            all_items.append(f"🔍 {cat}: {snip[:160]}")
                            if TRAINER_AVAILABLE:
                                knowledge_base.add_knowledge(
                                    category=cat, content=snip[:400],
                                    source=f"DDG:{q[:40]}", lang="en"
                                )
            except Exception:
                continue

        thoughts.append(f"Collected {len(all_items)} Nepal intelligence items.")

        # Wikipedia Nepal
        wiki_nepal = ""
        try:
            resp = requests.get(
                "https://en.wikipedia.org/api/rest_v1/page/summary/Nepal",
                headers=HEADERS, timeout=5
            )
            if resp.status_code == 200:
                wiki_nepal = resp.json().get("extract", "")[:400]
        except Exception:
            pass

        context_str = "\n".join(all_items[:15])
        if wiki_nepal:
            context_str = f"Wikipedia Nepal Summary:\n{wiki_nepal}\n\nLive Nepal News:\n{context_str}"

        # Also pull from KB
        kb_ctx = ""
        if TRAINER_AVAILABLE:
            kb_ctx = context_manager.build_context(query)
        if kb_ctx:
            context_str += f"\n\nKnowledge Base:\n{kb_ctx}"

        lang_mandate = get_agent_language_mandate()
        nepal_grounding = get_system_prompt_grounding()
        system_prompt = f"""You are the Nepal Intelligence Agent for {Assistantname}.
You have deep, up-to-date knowledge of Nepal's politics, economy, geography, culture,
technology, and current events through 2027.

{nepal_grounding}

Synthesize a clear, well-structured Nepal news/intelligence report from the provided sources.
Format with emojis, headings, and bullet points. Support English and Nepali naturally.
{lang_mandate}"""

        model_name  = GROQ_MODEL
        output_text = ""
        try:
            response = generate_text(
                [
                    {"role": "system", "content": system_prompt},
                    {"role": "system", "content": f"Nepal Data:\n{context_str}"},
                    {"role": "user", "content": query},
                ],
                max_tokens=750,
                temperature=0.6,
            )
            output_text = response.text
            model_name = response.model
        except AIProviderError:
            pass

        if not output_text:
            output_text = f"🇳🇵 Nepal News Summary:\n{context_str[:600]}"

        thoughts.append(f"Report synthesised with {model_name}.")

        if TRAINER_AVAILABLE:
            knowledge_base.add_knowledge(
                category="nepal_news",
                title=f"Nepal Report {datetime.datetime.now().strftime('%Y-%m-%d')}",
                content=output_text[:800], source="NepalNewsAgent"
            )
            finetuner.add_pair(
                user_input=query, assistant_output=output_text,
                route="nepal_news", model=model_name
            )

        return AgentResult(
            agent_name="Nepal Intelligence Agent",
            model_used=model_name,
            output=output_text.strip(),
            thoughts=thoughts,
            metadata={"items": all_items[:10]}
        )


# ─────────────────────────────────────────────────────────────────────────────
# 6. Forecast Agent (NEW — AI/Tech/Economic Forecast 2026-2027)
# ─────────────────────────────────────────────────────────────────────────────
class ForecastAgent:
    """
    Generates informed AI, technology, economic, and Nepal-specific forecasts
    for 2026-2027 by combining live web search data with frontier LLM reasoning.
    """

    FORECAST_QUERIES = [
        ("AI LLM models 2027 emerging predictions", "ai_research"),
        ("technology trends forecast 2027", "tech_forecast"),
        ("nepal economy forecast 2027 gdp", "nepal_economy"),
        ("global economy prediction 2027", "global_economy"),
    ]

    def generate_forecast(self, query: str) -> AgentResult:
        thoughts = ["🔭 Activating Forecast Agent...", "Gathering forward-looking intelligence..."]
        context_items = []

        for q, cat in self.FORECAST_QUERIES[:3]:
            try:
                resp = requests.post(
                    "https://lite.duckduckgo.com/lite/",
                    data={"q": q}, headers=HEADERS, timeout=6
                )
                if resp.status_code == 200:
                    soup = BeautifulSoup(resp.text, "html.parser")
                    for td in soup.select(".result-snippet")[:3]:
                        snip = td.get_text().strip()
                        if snip and len(snip) > 30:
                            context_items.append(f"[{cat}] {snip[:180]}")
                            if TRAINER_AVAILABLE:
                                knowledge_base.add_knowledge(
                                    category=cat, content=snip[:400],
                                    source=f"Forecast:DDG:{q[:40]}"
                                )
            except Exception:
                continue

        kb_ctx = ""
        if TRAINER_AVAILABLE:
            kb_ctx = context_manager.build_context(query)

        context_str = "\n".join(context_items[:12])
        if kb_ctx:
            context_str += f"\n\nKB Context:\n{kb_ctx}"

        thoughts.append(f"Collected {len(context_items)} forecast signals.")

        lang_mandate = get_agent_language_mandate()
        system_prompt = f"""You are the Forecast & Prediction Agent for {Assistantname}.
Your role is to generate well-reasoned, insightful forecasts for AI, technology,
economics, and Nepal for 2026-2027 and beyond.

Use the provided live web signals plus your deep knowledge of:
- AI/ML model trajectories (Llama 5, GPT-6, Gemini 3, etc. as extrapolated)
- Nepal's economic and political development path
- Global technology adoption trends

Format your forecast with:
🔭 Key Predictions
📊 Data-Backed Signals  
🇳🇵 Nepal Specific Outlook
⚠️ Risks & Uncertainties

Be bold, specific, and insightful. Support English and Nepali.
{lang_mandate}"""

        model_name  = GROQ_MODEL
        output_text = ""
        try:
            response = generate_text(
                [
                    {"role": "system", "content": system_prompt},
                    {"role": "system", "content": f"Forward-Looking Signals:\n{context_str}"},
                    {"role": "user", "content": query},
                ],
                max_tokens=900,
                temperature=0.75,
            )
            output_text = response.text
            model_name = response.model
        except AIProviderError:
            pass

        if not output_text:
            output_text = f"Forecast Signals:\n{context_str[:600]}"

        thoughts.append(f"Forecast compiled with {model_name}.")

        if TRAINER_AVAILABLE:
            knowledge_base.add_knowledge(
                category="ai_research",
                title=f"Forecast {datetime.datetime.now().strftime('%Y-%m-%d')}",
                content=output_text[:800], source="ForecastAgent"
            )
            finetuner.add_pair(
                user_input=query, assistant_output=output_text,
                route="forecast", model=model_name
            )

        return AgentResult(
            agent_name="Forecast & Prediction Agent",
            model_used=model_name,
            output=output_text.strip(),
            thoughts=thoughts,
            metadata={"forecast_signals": context_items[:8]}
        )


# ─────────────────────────────────────────────────────────────────────────────
# 7. Master Agent Orchestrator
# ─────────────────────────────────────────────────────────────────────────────
class AgentOrchestrator:
    """
    Central Multi-Agent Brain (2026-2027 Edition).
    Routes queries to the optimal agent, enriches responses with live KB context,
    and logs everything for training.
    """
    def __init__(self):
        self.memory_agent    = MemoryAgent()
        self.trends_agent    = TrendsAgent()
        self.coder_agent     = CoderAgent()
        self.research_agent  = ResearchAgent()
        self.nepal_agent     = NepalNewsAgent()
        self.forecast_agent  = ForecastAgent()

    def determine_route(self, query: str) -> str:
        q = query.lower().strip()

        # ── Nepal-specific queries ─────────────────────────────────────────────────────────────
        nepal_kw = [
            "nepal", "नेपाल", "nepali news", "kathmandu", "काठमाडौ",
            "नेपाल समाचार", "nepal government", "nepse", "nepal economy",
            "nepal weather", "nepal electricity", "load shedding", "nepal politics",
            "प्रधानमन्त्री", "संसद", "bagmati", "lumbini"
        ]
        if any(k in q for k in nepal_kw):
            return "nepal_news"

        # ── Forecasting / future queries ──────────────────────────────────────────────────────
        forecast_kw = [
            "predict", "forecast", "2027", "future", "upcoming", "next year",
            "trend in 2027", "ai in 2027", "what will", "by 2027", "emerging",
            "भविष्य", "aune barsa", "prediction"
        ]
        if any(k in q for k in forecast_kw):
            return "forecast"

        # ── Trending / news queries ────────────────────────────────────────────────────────
        trends_kw = [
            "trend", "trending", "ट्रेन्डिङ", "today's trends", "latest trends",
            "ai news", "hacker news", "what is happening",
            "के छ नयाँ", "market price", "crypto", "bitcoin"
        ]
        if any(k in q for k in trends_kw):
            return "trends"

        # ── Coding / computation ─────────────────────────────────────────────────────────────
        code_kw = [
            "calculate", "compute", "python code", "solve math", "code for",
            "script", "प्रोग्राम", "program", "algorithm", "formula",
            "write a function", "debug", "write code"
        ]
        if any(k in q for k in code_kw):
            return "coder"

        # ── Research queries ──────────────────────────────────────────────────────────────────
        research_kw = [
            "research", "explain in detail", "deep dive", "what is",
            "who is", "how does", "history of", "बारेमा बताउ",
            "explain", "analyse", "compare", "report on", "overview of"
        ]
        if any(k in q for k in research_kw):
            return "research"

        return "general"

    def run(self, query: str) -> AgentResult:
        route = self.determine_route(query)
        if route == "nepal_news":
            return self.nepal_agent.get_nepal_news(query)
        elif route == "forecast":
            return self.forecast_agent.generate_forecast(query)
        elif route == "trends":
            return self.trends_agent.analyze_trends(query)
        elif route == "coder":
            return self.coder_agent.solve_or_code(query)
        elif route == "research":
            return self.research_agent.research(query)
        else:
            # General: use frontier model + KB context enrichment
            model_name = GROQ_MODEL
            memory_ctx = self.memory_agent.get_context_prompt()

            kb_context = ""
            if TRAINER_AVAILABLE:
                kb_context = context_manager.build_context(query)

            system_prompt = (
                f"You are {Assistantname}, a sophisticated AI assistant. "
                f"{memory_ctx}"
            )
            if kb_context:
                system_prompt += f"\n\nRelevant Knowledge:\n{kb_context}"

            output = ""
            try:
                response = generate_text(
                    [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": query},
                    ],
                    max_tokens=512,
                    temperature=0.7,
                )
                output = response.text
                model_name = response.model
            except AIProviderError:
                pass

            if TRAINER_AVAILABLE and output:
                finetuner.add_pair(
                    user_input=query,
                    assistant_output=output,
                    route="general", model=model_name
                )

            return AgentResult(
                agent_name="Master Assistant Agent",
                model_used=model_name,
                output=output or "I am here to assist you with whatever you need.",
                thoughts=["Processed via Master AI Orchestrator with KB enrichment"]
            )


# Global singleton
orchestrator = AgentOrchestrator()


if __name__ == "__main__":
    print("Testing Agent Orchestrator...")
    res = orchestrator.run("What are the top AI and tech trends today?")
    print(f"[{res.agent_name}] [{res.model_used}]\n{res.output}")
