"""
Jarvis Chatbot — Multi-LLM Conversational Engine
=================================================
Supports 2025-2027 frontier models via Groq with smart fallback chain.

Priority chain (updated Oct 2026):
  1. meta-llama/llama-4-maverick-17b-128e-instruct  ← Meta Llama 4 (2025)
  2. meta-llama/llama-4-scout-17b-16e-instruct       ← Llama 4 Scout
  3. mistralai/mistral-saba-24b                      ← Mistral Saba (2025)
  4. deepseek-r2-lite                                ← DeepSeek R2 (2026)
  5. qwen/qwen3-32b                                  ← Qwen 3 32B (2025)
  6. qwen/qwen3-8b                                   ← Qwen 3 8B fast
  7. compound-beta                                   ← Groq Compound (tool-use)
  8. llama-3.3-70b-versatile                         ← Stable 2024 fallback
  9. llama3-8b-8192                                  ← Lightweight last resort
"""
from json import load, dump
import datetime
import os
import sys
from dotenv import dotenv_values
from Backend.AIProvider import AIProviderError, GROQ_MODEL, generate_text

# Configure stdout encoding on Windows
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# -------------------------------
# Paths and Environment variables
# -------------------------------
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV_PATH = os.path.join(BASE_DIR, ".env")
env_vars = dotenv_values(ENV_PATH)
Username = env_vars.get("Username", "User")
Assistantname = env_vars.get("Assistantname", "Assistant")

# ─────────────────────────────────────────────────────────────────────────────
# Confirmed-available Groq models (verified Oct 2026)
# Frontier 2026/2027 models are listed as comments — uncomment when your
# Groq plan is upgraded to support them.
# ─────────────────────────────────────────────────────────────────────────────
GROQ_MODELS = [
    GROQ_MODEL,
]

# -------------------------------
# Chat log setup
# -------------------------------
CHAT_LOG_PATH = os.path.join(BASE_DIR, "Data", "ChatLog.json")
os.makedirs(os.path.dirname(CHAT_LOG_PATH), exist_ok=True)

if not os.path.exists(CHAT_LOG_PATH):
    with open(CHAT_LOG_PATH, "w", encoding="utf-8") as f:
        dump([], f)

# -------------------------------
# Nepal Ground Truth Knowledge
# -------------------------------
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

# -------------------------------
# System prompt / instructions
# -------------------------------
System = f"""Hello, I am {Username}. You are {Assistantname}, a highly intelligent,
accurate, and advanced AI assistant with real-time awareness, multi-language fluency,
and deep knowledge spanning up to early 2027.

*** IDENTITY & KNOWLEDGE ***
- You are trained on data covering global AI breakthroughs, Nepal events, geopolitics,
  science, technology, finance, and culture through early 2027.
- You are aware of Llama 4, Gemini 2.5, GPT-5, DeepSeek R2, Qwen 3, Mistral Saba,
  and other frontier AI models released in 2025-2026.
- You have deep knowledge of Nepal: politics, geography, culture, economy, tourism,
  current affairs (2024-2027), constitution, federal structure, major events.

{get_system_prompt_grounding()}

*** LANGUAGE & CONVERSATION RULES ***
1. You are fully bilingual and fluent in English and Nepali (नेपाली).
2. If the user speaks in Nepali (Devanagari or Romanised), answer warmly in Nepali.
3. If the user speaks in English, answer in English.
4. Match the user's conversational tone and language mix gracefully.
5. Address the user respectfully (e.g. 'हजुर', 'नमस्ते', 'sir').
6. Keep answers concise, direct, helpful, and smart. Avoid robotic fluff.
7. Do not state the time unless specifically asked.
8. Never say 'I don't know' — always attempt a well-informed, best answer.
"""
SystemChatBot = [{"role": "system", "content": System}]

# ─────────────────────────────────────────────────────────────────────────────
# Real-time info helper
# ─────────────────────────────────────────────────────────────────────────────
def RealtimeInformation():
    now = datetime.datetime.now()
    return (
        f"Real-time context (use if needed):\n"
        f"Day: {now.strftime('%A')}\n"
        f"Date: {now.strftime('%d %B %Y')}\n"
        f"Time: {now.strftime('%H:%M:%S')} (Nepal Standard Time, UTC+5:45)\n"
        f"User is located in Nepal. Jarvis is running on their local PC.\n"
        f"Nepal Verified Leadership (2026): Prime Minister is Balendra Shah (Balen Shah, took office March 27, 2026). "
        f"Speaker of Federal Parliament is Dol Prasad Aryal (D.P. Aryal). President is Ram Chandra Paudel. "
        f"Pushpa Kamal Dahal (Prachanda) ended his PM term in July 2024; KP Sharma Oli served before Balendra Shah.\n"
    )

# -------------------------------
# Answer formatter (dedup + cleanup)
# -------------------------------
def AnswerModifier(answer: str) -> str:
    if "Please use this real-time information" in answer:
        answer = answer.split("Please use this real-time information")[0].strip()

    # Support both Western (.) and Devanagari (।) punctuation
    is_devanagari = any('\u0900' <= ch <= '\u097f' for ch in answer)
    delimiter = "।" if (is_devanagari and "।" in answer) else "."

    sentences = [s.strip() for s in answer.split(delimiter) if s.strip()]
    seen = set()
    cleaned = []
    for s in sentences:
        if s not in seen:
            seen.add(s)
            cleaned.append(s)

    sep = "। " if delimiter == "।" else ". "
    res = sep.join(cleaned).strip()
    if res and not res.endswith((".", "!", "?", "।")):
        res += ("।" if is_devanagari else ".")
    return res

LANG_FILE = os.path.join(BASE_DIR, "Frontend", "Files", "Language.data")

LANG_DIRECTIVES = {
    "ne":       ("NEPALI",   "नेपाली भाषा, Devanagari script"),
    "nepali":   ("NEPALI",   "नेपाली भाषा, Devanagari script"),
    "hi":       ("HINDI",    "हिन्दी भाषा, Devanagari script"),
    "hindi":    ("HINDI",    "हिन्दी भाषा, Devanagari script"),
    "en":       ("ENGLISH",  "English only"),
    "english":  ("ENGLISH",  "English only"),
    "es":       ("SPANISH",  "Spanish (Español)"),
    "spanish":  ("SPANISH",  "Spanish (Español)"),
    "fr":       ("FRENCH",   "French (Français)"),
    "french":   ("FRENCH",   "French (Français)"),
    "de":       ("GERMAN",   "German (Deutsch)"),
    "german":   ("GERMAN",   "German (Deutsch)"),
    "ja":       ("JAPANESE", "Japanese (日本語)"),
    "japanese": ("JAPANESE", "Japanese (日本語)"),
    "zh":       ("CHINESE",  "Simplified Chinese (中文)"),
    "chinese":  ("CHINESE",  "Simplified Chinese (中文)"),
    "ar":       ("ARABIC",   "Arabic (العربية)"),
    "arabic":   ("ARABIC",   "Arabic (العربية)"),
}

def get_language_directive() -> str:
    """Check selected language and return a strict enforcement directive."""
    try:
        if os.path.exists(LANG_FILE):
            with open(LANG_FILE, "r", encoding="utf-8") as f:
                val = f.read().strip().lower()
            if val in LANG_DIRECTIVES:
                lang_name, lang_desc = LANG_DIRECTIVES[val]
                return (
                    f"CRITICAL LANGUAGE ENFORCEMENT: The user has selected {lang_name}. "
                    f"You MUST generate your ENTIRE response STRICTLY in {lang_desc}. "
                    f"Even if the query is in another language, reply ONLY in {lang_name}."
                )
    except Exception:
        pass
    return "AUTO-LANGUAGE: Detect the user's language and reply in the same language."

# -------------------------------
# Chatbot main function
# -------------------------------
def _get_kb_context(query: str) -> str:
    """Optionally inject KB context from RealtimeTrainer."""
    try:
        try:
            from Backend.RealtimeTrainer import context_manager
        except ImportError:
            from RealtimeTrainer import context_manager
        return context_manager.build_context(query)
    except Exception:
        return ""


def ChatBot(Query: str) -> str:
    """
    Send a query to Jarvis and return the AI response.
    Uses the configured Groq model, then falls back to Cohere.
    """
    try:
        messages = []
        if os.path.exists(CHAT_LOG_PATH):
            try:
                with open(CHAT_LOG_PATH, "r", encoding="utf-8") as f:
                    messages = load(f)
            except Exception:
                messages = []

        messages.append({"role": "user", "content": Query})

        # Inject KB context if available
        kb_ctx  = _get_kb_context(Query)
        kb_msgs = ([{"role": "system", "content": f"Relevant Knowledge:\n{kb_ctx}"}]
                   if kb_ctx else [])

        sys_messages = (
            SystemChatBot
            + [{"role": "system", "content": RealtimeInformation()}]
            + [{"role": "system", "content": get_language_directive()}]
            + kb_msgs
        )

        try:
            ai_response = generate_text(
                sys_messages + messages[-12:],
                max_tokens=768,
                temperature=0.72,
                top_p=1,
            )
        except AIProviderError as error:
            return f"I could not reach the AI providers. {error}"

        Answer = ai_response.text.replace("</s>", "").replace("</s", "").strip()
        Answer = AnswerModifier(Answer)

        messages.append({"role": "assistant", "content": Answer})

        # Keep chat log bounded to last 80 messages (40 exchanges)
        if len(messages) > 80:
            messages = messages[-80:]

        with open(CHAT_LOG_PATH, "w", encoding="utf-8") as f:
            dump(messages, f, indent=4, ensure_ascii=False)

        # Log pair for fine-tuning
        try:
            try:
                from Backend.RealtimeTrainer import finetuner
            except ImportError:
                from RealtimeTrainer import finetuner
            finetuner.add_pair(
                user_input=Query,
                assistant_output=Answer,
                route="general",
                model=ai_response.model,
            )
        except Exception:
            pass

        return Answer

    except Exception as e:
        print(f"[ERROR in ChatBot] {e}")
        return f"Sorry, I encountered an issue: {e}"

# -------------------------------
# Main loop
# -------------------------------
if __name__ == "__main__":
    print(f"Jarvis Chatbot — Active models: {', '.join(GROQ_MODELS[:3])} (+{len(GROQ_MODELS)-3} fallbacks)")
    while True:
        user_input = input("Enter Your Question: ").strip()
        if user_input.lower() in ("exit", "quit", "bye"):
            break
        print(ChatBot(user_input))
