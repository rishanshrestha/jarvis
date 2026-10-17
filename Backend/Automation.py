import os
import sys
import subprocess
import webbrowser
import requests
import asyncio
import keyboard
from bs4 import BeautifulSoup
from dotenv import dotenv_values
from groq import Groq
from AppOpener import close as appclose, open as appopen
from pywhatkit.misc import search as pywhatkit_search, playonyt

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
GroqAPIkey = env_vars.get("GroqAPIkey")

# Initialize Groq Client
client = Groq(api_key=GroqAPIkey) if GroqAPIkey else None
GROQ_MODELS = ["openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b"]

useragent = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/115.0.0.0 Safari/537.36"
)

# -------------------------------
# Functions
# -------------------------------
def GoogleSearch(Topic):
    try:
        pywhatkit_search(Topic)
    except Exception:
        webbrowser.open(f"https://www.google.com/search?q={Topic}")
    return True

def Content(Topic):
    def OpenNotePad(File):
        try:
            subprocess.Popen(["notepad.exe", File])
        except Exception:
            pass

    def ContentWritterAPI(prompt):
        if not client:
            return "Groq client is not configured."
        messages = [
            {"role": "system", "content": f"Hello, I am {Username}, you are a professional content writer. Write clean and well-structured text for the requested topic."},
            {"role": "user", "content": prompt}
        ]

        completion = None
        for model_name in GROQ_MODELS:
            try:
                completion = client.chat.completions.create(
                    model=model_name,
                    messages=messages,
                    max_tokens=2048,
                    temperature=0.7,
                    top_p=1,
                    stream=True
                )
                break
            except Exception:
                continue

        if not completion:
            return "Unable to generate content right now."

        Answer = ""
        for chunk in completion:
            delta = chunk.choices[0].delta
            if delta and delta.content:
                Answer += delta.content

        return Answer.replace("</s>", "").replace("</s", "").strip()

    cleaned_topic = Topic.replace("Content", "").replace("content", "").strip()
    ContentByAI = ContentWritterAPI(cleaned_topic)

    safe_name = "".join(c for c in cleaned_topic if c.isalnum() or c in (" ", "_", "-")).rstrip()
    safe_name = safe_name.replace(" ", "_").lower() or "document"
    data_dir = os.path.join(BASE_DIR, "Data")
    os.makedirs(data_dir, exist_ok=True)
    filepath = os.path.join(data_dir, f"{safe_name}.txt")

    with open(filepath, "w", encoding="utf-8") as file:
        file.write(ContentByAI)

    OpenNotePad(filepath)
    return True

def YouTubeSearch(Topic):
    Url4Search = f"https://www.youtube.com/results?search_query={Topic}"
    webbrowser.open(Url4Search)
    return True

def PlayYoutube(query):
    try:
        playonyt(query)
    except Exception:
        webbrowser.open(f"https://www.youtube.com/results?search_query={query}")
    return True

def OpenApp(app):
    app_cleaned = app.strip()
    try:
        appopen(app_cleaned, match_closest=True, output=False, throw_error=True)
        return True
    except Exception:
        try:
            # Fallback to web search and opening first link
            url = f"https://www.google.com/search?q={app_cleaned}"
            headers = {"User-Agent": useragent}
            resp = requests.get(url, headers=headers, timeout=5)
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.text, "html.parser")
                links = soup.find_all("a", {"jsname": "UNckNb"})
                if links and links[0].get("href"):
                    webbrowser.open(links[0].get("href"))
                    return True
        except Exception:
            pass
        webbrowser.open(f"https://www.google.com/search?q={app_cleaned}")
        return True

def CloseApp(app):
    app_cleaned = app.strip()
    if "chrome" in app_cleaned.lower():
        return False
    try:
        appclose(app_cleaned, match_closest=True, output=False, throw_error=True)
        return True
    except Exception:
        return False

def System(command):
    cmd = command.strip().lower()
    if "mute" in cmd or "unmute" in cmd:
        keyboard.press_and_release("volume mute")
    elif "up" in cmd:
        for _ in range(5):
            keyboard.press_and_release("volume up")
    elif "down" in cmd:
        for _ in range(5):
            keyboard.press_and_release("volume down")
    return True

async def TranslateAndExecute(commands: list[str]):
    funcs = []
    for command in commands:
        cmd = command.strip()
        if cmd.startswith("open"):
            target = cmd[4:].strip()
            funcs.append(asyncio.to_thread(OpenApp, target))
        elif cmd.startswith("close"):
            target = cmd[5:].strip()
            funcs.append(asyncio.to_thread(CloseApp, target))
        elif cmd.startswith("play"):
            target = cmd[4:].strip()
            funcs.append(asyncio.to_thread(PlayYoutube, target))
        elif cmd.startswith("content"):
            target = cmd[7:].strip()
            funcs.append(asyncio.to_thread(Content, target))
        elif cmd.startswith("google search"):
            target = cmd[13:].strip()
            funcs.append(asyncio.to_thread(GoogleSearch, target))
        elif cmd.startswith("youtube search"):
            target = cmd[14:].strip()
            funcs.append(asyncio.to_thread(YouTubeSearch, target))
        elif cmd.startswith("system"):
            target = cmd[6:].strip()
            funcs.append(asyncio.to_thread(System, target))
        else:
            print(f"Unknown automation command: {cmd}")

    if funcs:
        results = await asyncio.gather(*funcs, return_exceptions=True)
        return results
    return []

async def Automation(commands: list[str]):
    return await TranslateAndExecute(commands)

if __name__ == "__main__":
    asyncio.run(Automation(["system mute"]))