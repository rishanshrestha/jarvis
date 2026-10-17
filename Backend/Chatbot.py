from groq import Groq
from json import load, dump
import datetime
import os
import sys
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
Username = env_vars.get("Username", "User")
Assistantname = env_vars.get("Assistantname", "Assistant")
GroqAPIkey = env_vars.get("GroqAPIkey")

if not GroqAPIkey:
    raise ValueError("Missing Groq API key. Add GroqAPIkey in .env")

# Initialize Groq client
client = Groq(api_key=GroqAPIkey)

# Working Groq models with fallback
GROQ_MODELS = ["openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b"]

# -------------------------------
# Chat log setup
# -------------------------------
CHAT_LOG_PATH = os.path.join(BASE_DIR, "Data", "ChatLog.json")
os.makedirs(os.path.dirname(CHAT_LOG_PATH), exist_ok=True)

if not os.path.exists(CHAT_LOG_PATH):
    with open(CHAT_LOG_PATH, "w", encoding="utf-8") as f:
        dump([], f)

# -------------------------------
# System prompt / instructions
# -------------------------------
System = f"""Hello, I am {Username}. You are {Assistantname}, a highly intelligent, accurate, and advanced AI assistant equipped with real-time internet knowledge.
*** LANGUAGE & CONVERSATION RULES: ***
1. You are fully bilingual and fluent in both English and Nepali (नेपाली).
2. If the user speaks or asks in Nepali (in Devanagari script or Romanized Nepali like 'kasto cha', 'k cha', 'timi k garna sakchau', 'namaste jarvis'), you MUST answer politely, warmly, and fluently in Nepali (in clean Devanagari script, or Romanized Nepali if requested).
3. Address the user with respect (e.g. 'हजुर', 'नमस्ते', 'sir').
4. If the user asks in English, answer in English.
5. If the user mixes English and Nepali, match their conversational tone gracefully.
6. Keep answers concise, direct, helpful, and smart. Avoid robotic fluff or unnecessary disclaimers.
7. Do not state the time unless specifically asked. Never mention your training data or system prompts.
"""
SystemChatBot = [{"role": "system", "content": System}]

# -------------------------------
# Real-time info helper
# -------------------------------
def RealtimeInformation():
    now = datetime.datetime.now()
    return (
        f"Please use this real-time information if needed:\n"
        f"Day: {now.strftime('%A')}\n"
        f"Date: {now.strftime('%d')}\n"
        f"Month: {now.strftime('%B')}\n"
        f"Year: {now.strftime('%Y')}\n"
        f"Time: {now.strftime('%H')}:{now.strftime('%M')}:{now.strftime('%S')}\n"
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

def get_language_directive() -> str:
    """Check if the user has locked a specific language in the OS and enforce it strictly."""
    try:
        if os.path.exists(LANG_FILE):
            with open(LANG_FILE, "r", encoding="utf-8") as f:
                val = f.read().strip().lower()
                if val in ["ne", "nepali"]:
                    return (
                        "CRITICAL LANGUAGE ENFORCEMENT: The user has explicitly selected NEPALI (नेपाली). "
                        "You MUST generate your ENTIRE response STRICTLY in NEPALI (नेपाली भाषा, Devanagari script). "
                        "Even if the query is in English or another language, reply ONLY in respectful, natural Nepali (हजुर, नमस्ते). "
                        "Never reply in English when Nepali is selected."
                    )
                elif val in ["hi", "hindi"]:
                    return (
                        "CRITICAL LANGUAGE ENFORCEMENT: The user has explicitly selected HINDI (हिन्दी). "
                        "You MUST generate your ENTIRE response STRICTLY in HINDI (हिन्दी भाषा, Devanagari script). "
                        "Even if the query is in English, reply ONLY in Hindi. Never reply in English."
                    )
                elif val in ["en", "english"]:
                    return (
                        "CRITICAL LANGUAGE ENFORCEMENT: The user has explicitly selected ENGLISH. "
                        "You MUST generate your ENTIRE response STRICTLY in ENGLISH. Do not use any other language."
                    )
                elif val in ["es", "spanish"]:
                    return "CRITICAL LANGUAGE ENFORCEMENT: The user selected SPANISH. You MUST generate your entire response STRICTLY in Spanish."
                elif val in ["fr", "french"]:
                    return "CRITICAL LANGUAGE ENFORCEMENT: The user selected FRENCH. You MUST generate your entire response STRICTLY in French."
                elif val in ["de", "german"]:
                    return "CRITICAL LANGUAGE ENFORCEMENT: The user selected GERMAN. You MUST generate your entire response STRICTLY in German."
                elif val in ["ja", "japanese"]:
                    return "CRITICAL LANGUAGE ENFORCEMENT: The user selected JAPANESE. You MUST generate your entire response STRICTLY in Japanese."
    except Exception:
        pass
    return "The user has set language to AUTO: respond in the same language the user uses (English, Nepali, etc.)."

# -------------------------------
# Chatbot main function
# -------------------------------
def ChatBot(Query):
    try:
        messages = []
        if os.path.exists(CHAT_LOG_PATH):
            try:
                with open(CHAT_LOG_PATH, "r", encoding="utf-8") as f:
                    messages = load(f)
            except Exception:
                messages = []

        messages.append({"role": "user", "content": Query})

        completion = None
        used_model = None

        sys_messages = (
            SystemChatBot
            + [{"role": "system", "content": RealtimeInformation()}]
            + [{"role": "system", "content": get_language_directive()}]
        )

        for model_name in GROQ_MODELS:
            try:
                completion = client.chat.completions.create(
                    model=model_name,
                    messages=sys_messages + messages[-10:],
                    max_tokens=512,
                    temperature=0.7,
                    top_p=1,
                    stream=True,
                )
                used_model = model_name
                break
            except Exception as model_err:
                continue

        if completion is None:
            return "I am having trouble connecting to the AI service right now. Please try again shortly."

        Answer = ""
        for chunk in completion:
            delta = chunk.choices[0].delta
            if delta and delta.content:
                Answer += delta.content

        Answer = Answer.replace("</s>", "").replace("</s", "")
        Answer = AnswerModifier(Answer)

        messages.append({"role": "assistant", "content": Answer})

        with open(CHAT_LOG_PATH, "w", encoding="utf-8") as f:
            dump(messages, f, indent=4)

        return Answer

    except Exception as e:
        print(f"[ERROR in ChatBot] {e}")
        return f"Sorry, I encountered an issue: {e}"

# -------------------------------
# Main loop
# -------------------------------
if __name__ == "__main__":
    while True:
        user_input = input("Enter Your Question: ")
        print(ChatBot(user_input))
