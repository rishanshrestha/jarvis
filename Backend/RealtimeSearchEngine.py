import datetime
import os
import sys
from json import load, dump
from dotenv import dotenv_values
from Backend.AIProvider import AIProviderError, GROQ_MODEL, generate_text
import requests
from bs4 import BeautifulSoup
import wikipedia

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
GROQ_MODELS = [GROQ_MODEL]

# -------------------------------
# Chat log setup
# -------------------------------
CHAT_LOG_PATH = os.path.join(BASE_DIR, "Data", "ChatLog.json")
os.makedirs(os.path.dirname(CHAT_LOG_PATH), exist_ok=True)

# -------------------------------
# System message
# -------------------------------
System = f"""Hello, I am {Username}, You are a very accurate and advanced AI assistant named {Assistantname} which has real-time up-to-date information from the internet.
*** Provide answers in a professional, direct, and conversational way.***
*** Answer the user's question accurately using the provided search data and real-time clock. ***"""

# -------------------------------
# Multi-source Web Search helper
# -------------------------------
def GoogleSearch(query):
    search_data = []

    # 1. Try DuckDuckGo Lite (very fast & reliable)
    try:
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        resp = requests.post("https://lite.duckduckgo.com/lite/", data={"q": query}, headers=headers, timeout=6)
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, "html.parser")
            snippets = [td.get_text().strip() for td in soup.select(".result-snippet")[:4] if td.get_text().strip()]
            if snippets:
                search_data.extend(snippets)
    except Exception:
        pass

    # 2. Try Wikipedia summary
    if len(search_data) < 2:
        try:
            wiki_summary = wikipedia.summary(query, sentences=3, auto_suggest=True)
            if wiki_summary:
                search_data.append(f"Wikipedia: {wiki_summary}")
        except Exception:
            pass

    # 3. Fallback to googlesearch library
    if not search_data:
        try:
            from googlesearch import search as gsearch
            results = list(gsearch(query, num_results=3))
            search_data.extend(results)
        except Exception:
            pass

    if search_data:
        formatted = f"Real-time search results for '{query}':\n[start]\n"
        for item in search_data:
            formatted += f"- {item}\n"
        formatted += "[end]"
        return formatted
    else:
        return f"No search results could be retrieved for '{query}'."

# -------------------------------
# Real-time information helper
# -------------------------------
def Information():
    now = datetime.datetime.now()
    return (
        f"Real-time system clock:\n"
        f"Day: {now.strftime('%A')}\n"
        f"Date: {now.strftime('%d')}\n"
        f"Month: {now.strftime('%B')}\n"
        f"Year: {now.strftime('%Y')}\n"
        f"Time: {now.strftime('%H')}:{now.strftime('%M')}:{now.strftime('%S')}\n"
    )

# -------------------------------
# Format answer
# -------------------------------
def AnswerModifier(Answer):
    lines = [line.strip() for line in Answer.split("\n") if line.strip()]
    return "\n".join(lines)

# -------------------------------
# Main search engine function
# -------------------------------
def RealtimeSearchEngine(prompt):
    try:
        messages = []
        if os.path.exists(CHAT_LOG_PATH):
            try:
                with open(CHAT_LOG_PATH, "r", encoding="utf-8") as f:
                    messages = load(f)
            except Exception:
                messages = []

        messages.append({"role": "user", "content": prompt})

        search_context = GoogleSearch(prompt)
        sys_msgs = [
            {"role": "system", "content": System},
            {"role": "system", "content": Information()},
            {"role": "system", "content": search_context},
        ]

        try:
            ai_response = generate_text(
                sys_msgs + messages[-6:],
                max_tokens=512,
                temperature=0.7,
                top_p=1,
            )
        except AIProviderError as error:
            return f"I could not reach the AI providers. {error}"

        Answer = ai_response.text
        Answer = Answer.replace("</s>", "").replace("</s", "")
        Answer = AnswerModifier(Answer)

        messages.append({"role": "assistant", "content": Answer})
        with open(CHAT_LOG_PATH, "w", encoding="utf-8") as f:
            dump(messages, f, indent=4)

        return Answer

    except Exception as e:
        print(f"[ERROR in RealtimeSearchEngine] {e}")
        return f"An error occurred while searching: {e}"

# -------------------------------
# Main loop
# -------------------------------
if __name__ == "__main__":
    while True:
        user_input = input("Enter Your Question: ")
        print(RealtimeSearchEngine(user_input))
