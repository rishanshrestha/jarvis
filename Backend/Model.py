import os
import sys
import re
import cohere
from cohere import UserMessage, ChatbotMessage
from dotenv import dotenv_values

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
CohereAPIkey = env_vars.get("CohereAPIkey")

# Create a Cohere client
co = cohere.Client(api_key=CohereAPIkey) if CohereAPIkey else None

funcs = [
    "exit", "general", "realtime", "open", "close", "play",
    "generate image", "system", "content", "google search",
    "youtube search", "reminder"
]

messages = []

preamble = """
You are a very accurate Decision-Making Model, which decides what kind of a query is given to you.
You understand both English and Nepali (including Devanagari script and Romanized Nepali).
You will decide whether a query is a 'general' query, a 'realtime' query, or is asking to perform any task or automation like 'open facebook, instagram', 'गीत बजाउ', 'क्रोम खोल'.
*** Do not answer any query, just decide what kind of query is given to you. ***
-> Respond with 'general ( query )' if a query can be answered by a conversational AI chatbot (e.g., 'who was akbar?', 'how are you?', 'नमस्ते तिमी को हौ?', 'kasto chau?').
-> Respond with 'realtime ( query )' if a query requires up to date real-time information or news (e.g., 'today weather', 'आजको मौसम', 'ताजा समाचार').
-> Respond with 'open (application name or website name)' if a query is asking to open any application or website (e.g. 'open chrome', 'यूट्यूब खोल').
-> Respond with 'close (application name)' if a query is asking to close any application (e.g. 'close notepad', 'बन्द गर').
-> Respond with 'play (song name)' if a query is asking to play any song or video (e.g. 'play despacito', 'गीत बजाउ nepali song').
-> Respond with 'generate image (image prompt)' if a query is requesting to generate an image (e.g. 'generate image of dragon', 'तस्विर बनाउ').
-> Respond with 'system (task name)' if a query is asking to mute, unmute, volume up, volume down.
-> Respond with 'content (topic)' if a query is asking to write any content, letter, email, or application.
-> Respond with 'google search (topic)' if a query is asking to search google.
-> Respond with 'youtube search (topic)' if a query is asking to search youtube.
*** If the user is saying goodbye or wants to end the conversation like 'bye jarvis', 'अलविदा', 'बिदा' respond with 'exit'.***
*** Respond with 'general (query)' if you can't decide. ***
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
    """Fallback classifier when AI API is unavailable, supporting English & Nepali."""
    p = prompt.strip().lower()
    
    # Exit / Farewell
    if p in ["exit", "bye", "goodbye", "quit", "close jarvis", "अलविदा", "बिदा", "bida", "alwida"]:
        return ["exit"]
        
    # Open
    if p.startswith("open "):
        return [f"open {p[5:].strip()}"]
    if "खोल" in p or "खोल्नु" in p or "khol" in p:
        target = p.replace("खोल", "").replace("खोल्नुहोस्", "").replace("खोल्नु", "").replace("kholnus", "").replace("khol", "").strip()
        if target:
            return [f"open {target}"]
            
    # Close
    if p.startswith("close "):
        return [f"close {p[6:].strip()}"]
    if "बन्द गर" in p or "banda gara" in p:
        target = p.replace("बन्द गर", "").replace("banda gara", "").strip()
        if target:
            return [f"close {target}"]
            
    # Play
    if p.startswith("play "):
        return [f"play {p[5:].strip()}"]
    if "गीत बजाउ" in p or "बजाउ" in p or "bajau" in p:
        target = p.replace("गीत बजाउ", "").replace("बजाउ", "").replace("geet bajau", "").replace("bajau", "").strip()
        if target:
            return [f"play {target}"]
            
    # Image Generation
    if p.startswith("generate image ") or p.startswith("image of "):
        return [f"generate image {p.replace('generate image', '').replace('image of', '').strip()}"]
    if "तस्विर बनाउ" in p or "चित्र बनाउ" in p or "photo banau" in p or "image banau" in p:
        target = p.replace("तस्विर बनाउ", "").replace("चित्र बनाउ", "").replace("photo banau", "").replace("image banau", "").strip()
        return [f"generate image {target or prompt}"]
        
    # System Controls
    if any(k in p for k in ["volume up", "volume down", "mute", "unmute", "आवाज बढाउ", "आवाज घटाउ"]):
        return [f"system {p}"]
        
    # Search
    if p.startswith("search ") or p.startswith("google ") or "खोज" in p or "khoja" in p:
        target = p.replace("google search", "").replace("search", "").replace("google", "").replace("खोज", "").replace("khoja", "").strip()
        return [f"google search {target or prompt}"]
        
    if p.startswith("youtube ") or "युट्युब" in p:
        target = p.replace("youtube search", "").replace("youtube", "").replace("युट्युब", "").strip()
        return [f"youtube search {target or prompt}"]
        
    # Content writing
    if p.startswith("write a ") or p.startswith("write an ") or p.startswith("content "):
        return [f"content {p.replace('content', '').strip()}"]
        
    # Realtime Info
    if any(k in p for k in ["who is", "who was", "news", "weather", "today", "current", "latest", "price of", "score of", "मौसम", "समाचार", "ताजा", "aaja", "mausam"]):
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
            model='command-r-plus-08-2024',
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
