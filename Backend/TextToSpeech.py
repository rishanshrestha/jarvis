import os
import time
import random
import asyncio
import glob
import uuid
import pygame
import pyttsx3
from dotenv import dotenv_values
import sys
import edge_tts

# Fix Windows asyncio Event loop is closed RuntimeError on pipe transport destructor
if sys.platform == "win32":
    try:
        from asyncio.proactor_events import _ProactorBasePipeTransport
        _orig_del = _ProactorBasePipeTransport.__del__
        def _safe_proactor_del(self, *args, **kwargs):
            try:
                _orig_del(self, *args, **kwargs)
            except RuntimeError as e:
                if "Event loop is closed" not in str(e):
                    raise
            except Exception:
                pass
        _ProactorBasePipeTransport.__del__ = _safe_proactor_del
    except Exception:
        pass

# Base paths
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV_PATH = os.path.join(BASE_DIR, ".env")
env_vars = dotenv_values(ENV_PATH)

# Path for temporary audio
AUDIO_DIR = os.path.join(BASE_DIR, "Data")
os.makedirs(AUDIO_DIR, exist_ok=True)
LANG_FILE = os.path.join(BASE_DIR, "Frontend", "Files", "Language.data")

# Neural Voices mapping for supported languages
LANGUAGE_VOICE_MAP = {
    "ne": env_vars.get("NepaliVoice") or "ne-NP-SagarNeural",     # Nepali Neural Voice
    "en": env_vars.get("AssistantVoice") or "en-CA-LiamNeural",    # English Neural Voice
    "hi": "hi-IN-MadhurNeural",                                   # Hindi Neural Voice
    "es": "es-ES-AlvaroNeural",                                   # Spanish Neural Voice
    "fr": "fr-FR-HenriNeural",                                    # French Neural Voice
    "de": "de-DE-ConradNeural",                                   # German Neural Voice
    "ja": "ja-JP-KeitaNeural",                                    # Japanese Neural Voice
    "zh": "zh-CN-YunxiNeural",                                    # Chinese Neural Voice
}

EnglishVoice = LANGUAGE_VOICE_MAP["en"]
NepaliVoice = LANGUAGE_VOICE_MAP["ne"]
HindiVoice = LANGUAGE_VOICE_MAP["hi"]

# -------------------------
# Language & Voice Detection
# -------------------------
def is_devanagari(text: str) -> bool:
    """Check if the text contains Devanagari characters (used in Nepali and Hindi)."""
    for ch in text:
        if '\u0900' <= ch <= '\u097f':
            return True
    return False

is_devanagari_nepali = is_devanagari  # Backwards compatibility alias

def is_japanese(text: str) -> bool:
    """Check if text contains Japanese Hiragana, Katakana, or Kanji."""
    for ch in text:
        if ('\u3040' <= ch <= '\u309f') or ('\u30a0' <= ch <= '\u30ff') or ('\u4e00' <= ch <= '\u9fff'):
            return True
    return False

def get_selected_language() -> str:
    """Read the user's active language preference if set in GUI."""
    try:
        if os.path.exists(LANG_FILE):
            with open(LANG_FILE, "r", encoding="utf-8") as f:
                val = f.read().strip().lower()
                if val:
                    return val
    except Exception:
        pass
    return "auto"

def choose_voice_for_text(text: str) -> str:
    """
    Intelligently select the correct neural voice.
    If the user has selected a specific language in the OS, STRICTLY talk in that language's voice.
    """
    lang_pref = get_selected_language()

    # Normalize lang_pref
    if lang_pref in ["ne", "nepali", "ne-np"]:
        return LANGUAGE_VOICE_MAP["ne"]
    elif lang_pref in ["hi", "hindi", "hi-in"]:
        return LANGUAGE_VOICE_MAP["hi"]
    elif lang_pref in ["en", "english", "en-us", "en-ca"]:
        return LANGUAGE_VOICE_MAP["en"]
    elif lang_pref in ["es", "spanish"]:
        return LANGUAGE_VOICE_MAP["es"]
    elif lang_pref in ["fr", "french"]:
        return LANGUAGE_VOICE_MAP["fr"]
    elif lang_pref in ["de", "german"]:
        return LANGUAGE_VOICE_MAP["de"]
    elif lang_pref in ["ja", "japanese"]:
        return LANGUAGE_VOICE_MAP["ja"]

    # If "auto" or unrecognized, detect from text content
    if is_japanese(text):
        return LANGUAGE_VOICE_MAP["ja"]
    if is_devanagari(text):
        return LANGUAGE_VOICE_MAP["ne"]

    return LANGUAGE_VOICE_MAP["en"]

# -------------------------
# Edge TTS functions
# -------------------------
def _cleanup_old_audio_files():
    """Clean up older audio files to prevent file clutter while avoiding locks."""
    try:
        files = glob.glob(os.path.join(AUDIO_DIR, "speech_*.mp3"))
        for f in files:
            try:
                # If older than 30 seconds, remove
                if time.time() - os.path.getmtime(f) > 30:
                    os.remove(f)
            except Exception:
                pass
    except Exception:
        pass

async def TextToAudioFile(text: str, voice: str) -> str:
    """Convert text to speech using Edge TTS and save to a unique MP3 file to prevent lock errors."""
    _cleanup_old_audio_files()

    file_id = f"speech_{int(time.time() * 1000)}_{uuid.uuid4().hex[:6]}.mp3"
    target_file = os.path.join(AUDIO_DIR, file_id)

    # Voice modulation
    if "ne-NP" in voice or "hi-IN" in voice:
        communicate = edge_tts.Communicate(text, voice, pitch="+0Hz", rate="+0%")
    elif "ja-JP" in voice or "zh-CN" in voice:
        communicate = edge_tts.Communicate(text, voice, pitch="+0Hz", rate="+0%")
    else:
        communicate = edge_tts.Communicate(text, voice, pitch="+5Hz", rate="+10%")

    await communicate.save(target_file)
    return target_file

def _play_audio(audio_path: str, func=lambda r=None: True):
    """Play the generated MP3 using pygame with safe unlock and unloading."""
    try:
        if not pygame.mixer.get_init():
            pygame.mixer.init()
        pygame.mixer.music.load(audio_path)
        pygame.mixer.music.play()
        clock = pygame.time.Clock()
        while pygame.mixer.music.get_busy():
            if func() is False:
                break
            clock.tick(10)
        pygame.mixer.music.stop()
        pygame.mixer.music.unload()
    except Exception as e:
        print(f"[AUDIO PLAYBACK ERROR] {e}")
    finally:
        try:
            if os.path.exists(audio_path):
                time.sleep(0.05)
                os.remove(audio_path)
        except Exception:
            pass

# -------------------------
# Offline pyttsx3 fallback
# -------------------------
def _offline_tts(text: str):
    try:
        engine = pyttsx3.init()
        engine.say(text)
        engine.runAndWait()
        engine.stop()
    except Exception as e:
        print(f"[OFFLINE TTS ERROR] {e}")

# -------------------------
# Main TextToSpeech function
# -------------------------
def TextToSpeech(text: str, func=lambda r=None: True):
    """
    Main TTS function for Jarvis with strict language preference enforcement.
    If user selects a language, Jarvis speaks strictly in that language's neural voice.
    """
    if not text or not text.strip():
        return

    try:
        voice = choose_voice_for_text(text)
        is_dev = is_devanagari(text)
        lang_pref = get_selected_language()

        # Handle very long text gracefully with language-appropriate summary
        delimiter = "।" if (is_dev and "।" in text) else "."
        chunks = text.split(delimiter)
        if len(chunks) > 4 and len(text) > 280:
            if lang_pref in ["ne", "nepali"] or (is_dev and lang_pref != "hi"):
                summary = delimiter.join(chunks[:2]) + "।" + " बाँकी विस्तृत जानकारी मोबाइल स्क्रिनमा उपलब्ध छ, हजुर।"
            elif lang_pref in ["hi", "hindi"]:
                summary = delimiter.join(chunks[:2]) + "।" + " बाकी विवरण मोबाइल स्क्रीन पर उपलब्ध है।"
            elif lang_pref in ["es", "spanish"]:
                summary = ".".join(chunks[:2]) + ". El resto de la información está en la pantalla."
            elif lang_pref in ["fr", "french"]:
                summary = ".".join(chunks[:2]) + ". Les détails sont affichés sur votre écran."
            elif lang_pref in ["de", "german"]:
                summary = ".".join(chunks[:2]) + ". Weitere Informationen finden Sie auf dem Bildschirm."
            elif lang_pref in ["ja", "japanese"]:
                summary = "詳細は画面に表示されています。"
            else:
                summary = ".".join(chunks[:2]) + ". " + random.choice([
                    "The rest of the response is available on your screen, sir.",
                    "Sir, please check the screen for the remaining information.",
                    "I have displayed the detailed information on your screen, sir."
                ])
            TextToSpeech(summary, func)
            return

        # Try online Edge TTS with appropriate voice
        audio_file = asyncio.run(TextToAudioFile(text, voice))
        _play_audio(audio_file, func)

    except Exception as e:
        print(f"[EDGE TTS ERROR] {e} - Falling back to offline TTS")
        _offline_tts(text)

# -------------------------
# Test main
# -------------------------
if __name__ == "__main__":
    test_texts = [
        "Hello sir, I am online and ready to assist you on mobile OS.",
        "नमस्ते हजुर! म जार्विस हुँ। म तपाईंलाई कसरी सहयोग गर्न सक्छु?"
    ]
    for t in test_texts:
        print("Speaking:", t)
        TextToSpeech(t)
