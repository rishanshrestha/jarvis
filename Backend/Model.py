import os
import sys
import re
import cohere
from cohere import UserMessage, ChatbotMessage
from dotenv import dotenv_values
from Backend.AIProvider import get_cohere_client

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
# Create a Cohere client
co = get_cohere_client()

funcs = [
    "exit", "general", "realtime", "open", "close", "play",
    "generate image", "system", "content", "google search",
    "youtube search", "reminder", "news", "weather", "forecast"
]

messages = []

preamble = """
You are a very accurate Decision-Making Model for Jarvis AI (2026 Edition).
You understand English, Nepali (Devanagari + Romanized), Hindi, and mixed queries.
You decide what kind of query is given to you — do NOT answer it.

*** CORE FUNCTIONS ***
-> Respond with 'general ( query )' for conversational or knowledge queries
   (e.g., 'who was Einstein?', 'how are you?', 'नमस्ते', 'k cha').
-> Respond with 'realtime ( query )' for queries needing live up-to-date information
   (e.g., 'today weather', 'आजको मौसम', 'ताजा समाचार', 'current AI news').
-> Respond with 'news ( query )' for news-specific requests
   (e.g., 'nepal news', 'latest AI news', 'समाचार के छ', 'BBC news today').
-> Respond with 'weather ( query )' for weather queries
   (e.g., 'kathmandu weather', 'मौसम कस्तो छ', 'will it rain today').
-> Respond with 'forecast ( query )' for future predictions or trend forecasts
   (e.g., 'AI trends 2027', 'nepal economy 2027', 'future of LLMs').
-> Respond with 'open (application or website name)' for open requests
   (e.g., 'open chrome', 'youtube खोल', 'facebook open gara').
-> Respond with 'close (application name)' for close requests
   (e.g., 'close notepad', 'बन्द गर').
-> Respond with 'play (song name)' for music/video play requests
   (e.g., 'play despacito', 'nepali song bajau', 'गीत बजाउ').
-> Respond with 'generate image (image prompt)' for image creation requests
   (e.g., 'generate image of dragon', 'तस्विर बनाउ', 'make a photo of mountain').
-> Respond with 'system (task)' for volume/mute/screen controls
   (e.g., 'mute', 'volume up', 'आवाज बढाउ', 'screenshot').
-> Respond with 'content (topic)' for writing tasks
   (e.g., 'write an essay on AI', 'application लेख', 'email लेख्नु').
-> Respond with 'google search (query)' for Google search requests.
-> Respond with 'youtube search (query)' for YouTube search requests.
-> Respond with 'reminder (task at time)' for reminder/alarm requests.
*** If user says goodbye ('bye', 'अलविदा', 'bida', 'exit jarvis'), respond with 'exit'. ***
*** If unsure, respond with 'general (query)'. ***
"""

ChatHistory = [
    UserMessage(message="how are you?"),
    ChatbotMessage(message="general how are you?"),
    UserMessage(message="नमस्ते तिमी कस्तो छौ?"),
    ChatbotMessage(message="general नमस्ते तिमी कस्तो छौ?"),
    UserMessage(message="open chrome and tell me about mahatma gandhi."),
    ChatbotMessage(message="open chrome, general tell me about mahatma gandhi."),
    UserMessage(message="गीत बजाउ nepali song"),
    ChatbotMessage(message="play nepali song"),
    UserMessage(message="open chrome and firefox"),
    ChatbotMessage(message="open chrome, open firefox"),
    UserMessage(message="chat with me."),
    ChatbotMessage(message="general chat with me."),
]

def _heuristic_decision(prompt: str) -> list[str]:
    """Fallback classifier when AI API is unavailable, supporting English, Nepali, Hindi."""
    p = prompt.strip().lower()

    # Exit / Farewell
    if p in ["exit", "bye", "goodbye", "quit", "close jarvis", "अलविदा", "बिदा",
             "bida", "alwida", "bye jarvis", "jarvis band gara"]:
        return ["exit"]

    # Forecast / predictions
    if any(k in p for k in ["2027", "predict", "forecast", "future of", "ai in 2027",
                             "trend 2027", "भविष्य", "aune barsa"]):
        return [f"forecast {prompt}"]

    # News
    if any(k in p for k in ["nepal news", "samacchar", "समाचार", "ताजा खबर",
                             "latest news", "bbc news", "ai news today"]):
        return [f"news {prompt}"]

    # Weather
    if any(k in p for k in ["weather", "mausam", "मौसम", "will it rain", "temperature"]):
        return [f"weather {prompt}"]

    # Open
    if p.startswith("open "):
        return [f"open {p[5:].strip()}"]
    if any(k in p for k in ["खोल", "खोल्नु", "khol"]):
        target = p.replace("खोल", "").replace("खोल्नुहोस्", "").replace(
            "खोल्नु", "").replace("kholnus", "").replace("khol", "").strip()
        if target:
            return [f"open {target}"]

    # Close
    if p.startswith("close "):
        return [f"close {p[6:].strip()}"]
    if any(k in p for k in ["बन्द गर", "banda gara"]):
        target = p.replace("बन्द गर", "").replace("banda gara", "").strip()
        if target:
            return [f"close {target}"]

    # Play
    if p.startswith("play "):
        return [f"play {p[5:].strip()}"]
    if any(k in p for k in ["गीत बजाउ", "बजाउ", "bajau", "music bajau"]):
        target = p.replace("गीत बजाउ", "").replace("बजाउ", "").replace(
            "geet bajau", "").replace("bajau", "").strip()
        if target:
            return [f"play {target}"]

    # Image Generation
    if p.startswith("generate image ") or p.startswith("image of "):
        return [f"generate image {p.replace('generate image', '').replace('image of', '').strip()}"]
    if any(k in p for k in ["तस्विर बनाउ", "चित्र बनाउ", "photo banau", "image banau"]):
        target = p.replace("तस्विर बनाउ", "").replace("चित्र बनाउ", "").replace(
            "photo banau", "").replace("image banau", "").strip()
        return [f"generate image {target or prompt}"]

    # System Controls
    if any(k in p for k in ["volume up", "volume down", "mute", "unmute",
                             "आवाज बढाउ", "आवाज घटाउ", "screenshot"]):
        return [f"system {p}"]

    # Google / YouTube Search
    if p.startswith("search ") or p.startswith("google ") or any(k in p for k in ["खोज", "khoja"]):
        target = p.replace("google search", "").replace("search", "").replace(
            "google", "").replace("खोज", "").replace("khoja", "").strip()
        return [f"google search {target or prompt}"]
    if p.startswith("youtube ") or any(k in p for k in ["युट्युब", "youtube ma khoj"]):
        target = p.replace("youtube search", "").replace("youtube", "").replace(
            "युट्युब", "").strip()
        return [f"youtube search {target or prompt}"]

    # Content writing
    if any(p.startswith(k) for k in ["write a ", "write an ", "content ", "लेख ", "निबन्ध"]):
        return [f"content {p.replace('content', '').strip()}"]

    # Realtime Info
    if any(k in p for k in ["who is", "who was", "news", "weather", "today", "current",
                             "latest", "price of", "score of", "मौसम", "समाचार", "ताजा",
                             "aaja", "mausam", "abhi", "अहिले"]):
        return [f"realtime {prompt}"]

    return [f"general {prompt}"]

def FirstLayerDMM(prompt: str = "test", depth: int = 0) -> list[str]:
    if not prompt or not prompt.strip():
        return []

    if depth > 2 or not co:
        return _heuristic_decision(prompt)

    try:
        messages.append({"role": "User", "content": f"{prompt}"})

        stream = co.chat_stream(
            model='command-r-08-2024',
            message=prompt,
            temperature=0.3,
            chat_history=ChatHistory,
            prompt_truncation='OFF',
            connectors=[],
            preamble=preamble
        )

        response_text = ""
        for event in stream:
            if event.event_type == "text-generation":
                response_text += event.text

        response_text = response_text.replace("\n", "").strip()
        response_parts = [i.strip() for i in response_text.split(",") if i.strip()]

        temp = []
        for task in response_parts:
            for func in funcs:
                if task.startswith(func):
                    temp.append(task)
                    break

        if '(query)' in temp or not temp:
            return _heuristic_decision(prompt)

        return temp

    except Exception as e:
        print(f"[FirstLayerDMM fallback] {e}")
        return _heuristic_decision(prompt)

if __name__ == "__main__":
    while True:
        user_input = input(">>> ")
        print(FirstLayerDMM(user_input))
