import os
import sys
import time
import atexit
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
from dotenv import dotenv_values
import mtranslate as mt

# -------------------------------
# Paths and Environment variables
# -------------------------------
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV_PATH = os.path.join(BASE_DIR, ".env")
env_vars = dotenv_values(ENV_PATH)
DefaultInputLang = env_vars.get("InputLanguage") or "auto"

HTML_PATH = os.path.join(BASE_DIR, "Data", "Voice.html")
TEMP_DIR = os.path.join(BASE_DIR, "Frontend", "Files")
LANG_FILE = os.path.join(TEMP_DIR, "Language.data")
os.makedirs(TEMP_DIR, exist_ok=True)
os.makedirs(os.path.join(BASE_DIR, "Data"), exist_ok=True)

# -------------------------------
# Generate Dynamic Multi-Language HTML
# -------------------------------
HtmlCode = '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Jarvis Multi-Language Speech Recognition</title>
</head>
<body>
    <button id="start" onclick="startRecognition()">Start Recognition</button>
    <button id="end" onclick="stopRecognition()">Stop Recognition</button>
    <p id="output"></p>
    <script>
        const output = document.getElementById('output');
        let recognition;

        function getParam(name) {
            const params = new URLSearchParams(window.location.search);
            return params.get(name);
        }

        function startRecognition() {
            const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
            if (!SpeechRec) return;
            recognition = new SpeechRec();
            
            // Dynamic language selection (ne-NP for Nepali, en-US for English)
            const targetLang = getParam('lang') || 'ne-NP';
            recognition.lang = targetLang;
            recognition.continuous = true;
            recognition.interimResults = false;

            recognition.onresult = function(event) {
                const transcript = event.results[event.results.length - 1][0].transcript;
                output.textContent += " " + transcript;
            };

            recognition.onerror = function(event) {
                console.log("Recognition error:", event.error);
            };

            recognition.onend = function() {
                try { recognition.start(); } catch(e) {}
            };
            recognition.start();
        }

        function stopRecognition() {
            if (recognition) {
                recognition.onend = null;
                recognition.stop();
            }
            output.innerHTML = "";
        }
    </script>
</body>
</html>'''

with open(HTML_PATH, "w", encoding="utf-8") as f:
    f.write(HtmlCode)

# -------------------------------
# Setup Chrome WebDriver (Lazy)
# -------------------------------
_driver = None

def get_driver():
    global _driver
    if _driver is not None:
        try:
            _ = _driver.title
            return _driver
        except Exception:
            _driver = None

    chrome_options = Options()
    user_agent = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/115.0.0.0 Safari/537.36"
    )
    chrome_options.add_argument(f"user-agent={user_agent}")
    chrome_options.add_argument("--use-fake-ui-for-media-stream")
    chrome_options.add_argument("--window-position=-3000,-3000")
    chrome_options.add_argument("--window-size=300,200")
    chrome_options.add_argument("--log-level=3")
    chrome_options.add_experimental_option("excludeSwitches", ["enable-logging"])

    try:
        service = Service(ChromeDriverManager().install())
        _driver = webdriver.Chrome(service=service, options=chrome_options)
    except Exception as e:
        print(f"[ERROR initializing Chrome driver] {e}")
        _driver = None

    return _driver

def close_driver():
    global _driver
    if _driver:
        try:
            _driver.quit()
        except Exception:
            pass
        _driver = None

atexit.register(close_driver)

# -------------------------------
# Helpers
# -------------------------------
def GetSelectedLanguageCode():
    """Returns the speech recognition language code based on user selection."""
    try:
        if os.path.exists(LANG_FILE):
            with open(LANG_FILE, "r", encoding="utf-8") as file:
                val = file.read().strip().lower()
                lang_map = {
                    "en": "en-US", "english": "en-US", "en-us": "en-US",
                    "ne": "ne-NP", "nepali": "ne-NP", "ne-np": "ne-NP",
                    "hi": "hi-IN", "hindi": "hi-IN",
                    "es": "es-ES", "spanish": "es-ES",
                    "fr": "fr-FR", "french": "fr-FR",
                    "de": "de-DE", "german": "de-DE",
                    "ja": "ja-JP", "japanese": "ja-JP",
                    "zh": "zh-CN", "chinese": "zh-CN"
                }
                if val in lang_map:
                    return lang_map[val]
    except Exception:
        pass
    # In 'auto' mode, default to 'ne-NP' which captures both Nepali and English tech loanwords
    return "ne-NP" if DefaultInputLang.lower().startswith("ne") or DefaultInputLang == "auto" else "en-US"

def SetAssistantStatus(Status):
    try:
        with open(os.path.join(TEMP_DIR, "Status.data"), "w", encoding="utf-8") as file:
            file.write(Status)
    except Exception:
        pass

def GetMicrophoneStatus():
    try:
        mic_file = os.path.join(TEMP_DIR, "Mic.data")
        if os.path.exists(mic_file):
            with open(mic_file, "r", encoding="utf-8") as file:
                return file.read().strip()
    except Exception:
        pass
    return "True"

def QueryModifier(Query: str) -> str:
    if not Query or not Query.strip():
        return ""
    q = Query.strip()

    # Check if Devanagari / Nepali
    is_devanagari = any('\u0900' <= ch <= '\u097f' for ch in q)
    if is_devanagari:
        nepali_question_words = ["के", "को", "कहाँ", "कहिले", "किन", "कुन", "कस्तो", "कसरी", "हौ"]
        if any(w in q for w in nepali_question_words):
            if not q.endswith("?"):
                q = q.rstrip("।!.") + "?"
        else:
            if not q.endswith(("।", "?", "!")):
                q = q.rstrip(".") + "।"
        return q

    # English query formatting
    new_query = q.lower()
    query_words = new_query.split()
    question_words = ["how", "what", "who", "where", "when", "why", "which", "whose", "whom", "can you", "what's", "how's"]

    if any(new_query.startswith(word) for word in question_words):
        if query_words[-1][-1] in ['.', '?', '!']:
            new_query = new_query[:-1] + "?"
        else:
            new_query += "?"
    else:
        if query_words[-1][-1] in ['.', '?', '!']:
            new_query = new_query[:-1] + "."
        else:
            new_query += "."
    return new_query.capitalize()

def UniversalTranslator(Text):
    try:
        return mt.translate(Text, "en", "auto").capitalize()
    except Exception:
        return Text

# -------------------------------
# Speech Recognition (via Selenium)
# -------------------------------
def SpeechRecognition(timeout_seconds: float = 30.0):
    drv = get_driver()
    if not drv:
        time.sleep(1)
        return ""

    lang_code = GetSelectedLanguageCode()
    abs_html = os.path.abspath(HTML_PATH).replace("\\", "/")
    file_url = f"file:///{abs_html}?lang={lang_code}"

    try:
        # Load speech recognition page with target language
        drv.get(file_url)
        start_btn = drv.find_element(By.ID, "start")
        start_btn.click()
    except Exception as e:
        print(f"[SpeechRecognition Start Error] {e}")
        return ""

    start_time = time.time()
    while True:
        # Check if user toggled microphone off
        if GetMicrophoneStatus() != "True":
            try:
                drv.find_element(By.ID, "end").click()
            except Exception:
                pass
            return ""

        # Check timeout to avoid indefinite hanging
        if timeout_seconds and (time.time() - start_time > timeout_seconds):
            try:
                drv.find_element(By.ID, "end").click()
            except Exception:
                pass
            return ""

        try:
            text_el = drv.find_element(By.ID, "output")
            Text = text_el.text.strip()
            if Text:
                drv.find_element(By.ID, "end").click()
                # Return the natural query without discarding Nepali
                return QueryModifier(Text)
        except Exception:
            pass

        time.sleep(0.2)

if __name__ == "__main__":
    print(f"Speech recognition test (Language: {GetSelectedLanguageCode()}). Speak into your microphone...")
    while True:
        recognized = SpeechRecognition()
        if recognized:
            print("Recognized:", recognized)
