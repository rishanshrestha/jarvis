#!/usr/bin/env python3
"""
=============================================================================
JARVIS FOR TERMUX - ANDROID ADVANCED STANDALONE EDITION
=============================================================================
Runs directly on Android inside Termux with full Termux:API integration:
- Battery status & hardware metrics
- Android Speech-to-Text (STT) voice input
- Termux Text-to-Speech (TTS) voice output
- Android push notifications & haptic feedback
- App / URL launching & phone actions
- Groq-powered multi-model bilingual conversational AI (English & Nepali)
- Integrated Nepal Knowledge & 2026 Verified Ground Truth
=============================================================================
"""

import os
import sys
import json
import shutil
import datetime
import subprocess
import ipaddress
from urllib.parse import urlparse
from typing import Dict, Any, List, Optional
from dotenv import dotenv_values
import requests
from Backend.AIProvider import AIProviderError, GROQ_MODEL, generate_text

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# Try importing rich for terminal aesthetics
try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.markdown import Markdown
    from rich.table import Table
    console = Console()
    def print_jarvis(text, title="JARVIS"):
        console.print(Panel(Markdown(text), title=f"[bold cyan]🤖 {title}[/bold cyan]", border_style="cyan"))
    def print_status(text):
        console.print(f"[bold yellow]⚙ {text}[/bold yellow]")
    def print_info(text):
        console.print(f"[bold green]✓ {text}[/bold green]")
except ImportError:
    class MockConsole:
        def print(self, text):
            print(text)
    console = MockConsole()
    def print_jarvis(text, title="JARVIS"):
        print(f"\n--- {title} ---\n{text}\n" + "-" * 30)
    def print_status(text):
        print(f"[i] {text}")
    def print_info(text):
        print(f"[✓] {text}")

# ─────────────────────────────────────────────────────────────────────────────
# Paths & Environment
# ─────────────────────────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

ENV_PATH = os.path.join(BASE_DIR, ".env")
env_vars = dotenv_values(ENV_PATH) if os.path.exists(ENV_PATH) else {}

Username = env_vars.get("Username") or os.environ.get("Username") or "Sir"
Assistantname = env_vars.get("Assistantname") or os.environ.get("Assistantname") or "JARVIS"
UltronServerURL = (
    env_vars.get("ULTRON_SERVER_URL") or os.environ.get("ULTRON_SERVER_URL") or ""
).rstrip("/")
UltronAPIToken = env_vars.get("ULTRON_API_TOKEN") or os.environ.get("ULTRON_API_TOKEN")

# Import Nepal Knowledge Base
try:
    from Backend.nepal_knowledge import get_system_prompt_grounding, get_nepal_context
except ImportError:
    try:
        from nepal_knowledge import get_system_prompt_grounding, get_nepal_context
    except ImportError:
        def get_system_prompt_grounding():
            return "Prime Minister of Nepal: Balendra Shah (took office March 27, 2026). Speaker: Dol Prasad Aryal."
        def get_nepal_context(q=""):
            return ""

# ─────────────────────────────────────────────────────────────────────────────
# Termux:API Hardware & Sensor Utilities
# ─────────────────────────────────────────────────────────────────────────────
def has_termux_api() -> bool:
    """Checks if termux-battery-status binary is reachable."""
    return shutil.which("termux-battery-status") is not None


def termux_get_battery() -> Dict[str, Any]:
    """Retrieve live battery stats from Android via Termux:API."""
    try:
        res = subprocess.run(
            ["termux-battery-status"],
            capture_output=True, text=True, timeout=3
        )
        if res.returncode == 0:
            return json.loads(res.stdout)
    except Exception:
        pass
    return {"percentage": 100, "status": "UNKNOWN", "temperature": 28.0, "plugged": "UNPLUGGED"}


def termux_speak(text: str):
    """Speak text using Termux TTS engine."""
    clean_text = text.replace("*", "").replace("#", "").replace("`", "").strip()
    # Speak first 280 characters to keep it snappy on mobile
    clean_text = clean_text[:280]
    try:
        subprocess.run(
            ["termux-tts-speak", clean_text],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10
        )
    except Exception:
        pass


def termux_listen() -> str:
    """Capture speech input using Android voice recognition via Termux:API."""
    try:
        print_status("🎙️ Listening... (Speak into your phone microphone)")
        res = subprocess.run(
            ["termux-speech-to-text"],
            capture_output=True, text=True, timeout=8
        )
        if res.returncode == 0 and res.stdout.strip():
            return res.stdout.strip()
    except Exception:
        pass
    return ""


def termux_notify(title: str, content: str):
    """Push an Android system notification banner."""
    try:
        subprocess.run(
            ["termux-notification", "--title", title, "--content", content],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3
        )
    except Exception:
        pass


def termux_vibrate(ms: int = 200):
    """Trigger phone haptic vibration."""
    try:
        subprocess.run(
            ["termux-vibrate", "-d", str(ms)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2
        )
    except Exception:
        pass


def termux_open(url: str):
    """Open URL or app intent in Android default browser/handler."""
    try:
        subprocess.run(
            ["termux-open-url", url],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3
        )
    except Exception:
        pass


def get_ultron_server_config():
    if not UltronServerURL:
        return None, None
    if not UltronAPIToken:
        return None, "ULTRON_API_TOKEN is required when ULTRON_SERVER_URL is configured."

    parsed_server = urlparse(UltronServerURL)
    try:
        server_address = ipaddress.ip_address(parsed_server.hostname or "")
    except ValueError:
        return None, "ULTRON_SERVER_URL must use the laptop's private LAN IPv4 address."

    if (
        parsed_server.scheme != "http"
        or not isinstance(server_address, ipaddress.IPv4Address)
        or not server_address.is_private
        or server_address.is_loopback
        or server_address.is_link_local
        or parsed_server.username
        or parsed_server.password
        or parsed_server.path not in ("", "/")
        or parsed_server.query
        or parsed_server.fragment
    ):
        return None, "Only a private IPv4 LAN server URL is allowed for this client."
    return UltronServerURL, None


def finish_local_action(query: str, reply: str) -> str:
    """Keep local phone actions local and sync their result to shared memory."""
    server_url, config_error = get_ultron_server_config()
    if config_error:
        return f"{reply}\n\nMemory sync warning: {config_error}"
    if not server_url:
        return reply

    try:
        response = requests.post(
            f"{server_url}/api/memory/turn",
            json={"query": query, "reply": reply},
            headers={"Authorization": f"Bearer {UltronAPIToken}"},
            timeout=10,
        )
        if response.status_code == 401:
            return f"{reply}\n\nMemory sync warning: laptop authentication failed."
        response.raise_for_status()
    except requests.RequestException as error:
        return f"{reply}\n\nMemory sync warning: could not reach laptop: {error}"
    return reply


# ─────────────────────────────────────────────────────────────────────────────
# Conversational AI Engine
# ─────────────────────────────────────────────────────────────────────────────
def build_system_prompt() -> str:
    nepal_facts = get_system_prompt_grounding()
    battery = termux_get_battery()
    pct = battery.get("percentage", 100)
    charging = "Charging" if battery.get("plugged") != "UNPLUGGED" else "Discharging"

    return f"""Hello, I am {Username}. You are {Assistantname}, a sophisticated AI assistant running directly on my Android phone via Termux.

*** ENVIRONMENT & PHONE CONTEXT ***
- Platform: Android (Termux Standalone Shell)
- Battery: {pct}% ({charging})
- Time: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')} (Nepal Standard Time, UTC+5:45)

{nepal_facts}

*** CORE BEHAVIOR RULES ***
1. You are fully bilingual and fluent in English and Nepali (नेपाली).
2. If the user speaks in Nepali (Devanagari or Romanised like 'k cha', 'namaste', 'hajur'), reply respectfully and warmly in Nepali.
3. If the user speaks in English, reply in English.
4. Keep answers concise, highly intelligent, and direct (suitable for mobile reading and TTS voice).
5. If the user asks to check phone battery, open a link, or send a notification, acknowledge it directly.
"""


conversation_history = [{"role": "system", "content": build_system_prompt()}]


def ask_jarvis(user_input: str) -> str:
    """Route user query with context to Groq models."""
    q_lower = user_input.lower()

    # 1. Direct Phone Hardware Commands
    if any(k in q_lower for k in ["battery", "battery status", "charge", "ब्याट्री"]):
        bat = termux_get_battery()
        pct = bat.get("percentage", "N/A")
        plugged = bat.get("plugged", "UNPLUGGED")
        temp = bat.get("temperature", 28)
        termux_vibrate(150)
        reply = f"🔋 Battery Status: **{pct}%**\n- State: {plugged}\n- Temperature: {temp}°C"
        return finish_local_action(user_input, reply)

    if any(k in q_lower for k in ["vibrate", "phone vibrate", "कम्पन"]):
        termux_vibrate(400)
        return finish_local_action(user_input, "📳 Phone vibrated successfully.")

    if any(k in q_lower for k in ["notify me", "send notification", "alert"]):
        termux_notify("JARVIS AI Alert", user_input)
        termux_vibrate(100)
        return finish_local_action(
            user_input, "🔔 Notification pushed to your Android notification tray."
        )

    if q_lower.startswith("open http") or q_lower.startswith("open www"):
        url = user_input.replace("open", "").strip()
        if not url.startswith("http"):
            url = "https://" + url
        termux_open(url)
        return finish_local_action(
            user_input, f"🌐 Opening {url} on your Android device."
        )

    server_url, config_error = get_ultron_server_config()
    if config_error:
        return config_error
    if server_url:

        try:
            response = requests.post(
                f"{server_url}/api/chat",
                json={"query": user_input, "lang": "ne" if any(
                    "\u0900" <= char <= "\u097f" for char in user_input
                ) else "en"},
                headers={"Authorization": f"Bearer {UltronAPIToken}"},
                timeout=45,
            )
            if response.status_code == 401:
                return "Laptop authentication failed. Check ULTRON_API_TOKEN on both devices."
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict):
                return "The laptop server returned an invalid assistant response."
            reply = payload.get("reply")
            if not isinstance(reply, str) or not reply.strip():
                return "The laptop server returned an invalid assistant response."
            return reply
        except requests.RequestException as error:
            return f"Could not reach the laptop assistant server: {error}"
        except ValueError as error:
            return f"The laptop server returned invalid JSON: {error}"

    # 2. Add targeted Nepal context if relevant
    nepal_ctx = get_nepal_context(user_input)
    augmented_input = user_input
    if nepal_ctx and any(k in q_lower for k in ["nepal", "prime minister", "speaker", "province", "balen", "नेपाल"]):
        augmented_input = f"{user_input}\n\n[Context Grounding:\n{nepal_ctx[:400]}]"

    conversation_history.append({"role": "user", "content": augmented_input})
    messages = [conversation_history[0]] + conversation_history[-8:]

    try:
        response = generate_text(
            messages,
            temperature=0.7,
            max_tokens=650,
            model=GROQ_MODEL,
        )
    except AIProviderError as error:
        return f"I could not reach the AI providers. {error}"

    conversation_history.append({"role": "assistant", "content": response.text})
    return response.text


# ─────────────────────────────────────────────────────────────────────────────
# Interactive CLI Loop
# ─────────────────────────────────────────────────────────────────────────────
def main():
    has_api = has_termux_api()
    battery = termux_get_battery()

    console.print(f"\n[bold cyan]╔══════════════════════════════════════════════════════════════╗[/bold cyan]")
    console.print(f"[bold cyan]║            JARVIS OS — ANDROID TERMUX STANDALONE             ║[/bold cyan]")
    console.print(f"[bold cyan]║     Bilingual AI Assistant (English & नेपाली) | 2026 Core    ║[/bold cyan]")
    console.print(f"[bold cyan]╚══════════════════════════════════════════════════════════════╝[/bold cyan]\n")

    console.print(f"👤 User: [bold green]{Username}[/bold green] | 🤖 Assistant: [bold cyan]{Assistantname}[/bold cyan]")
    console.print(f"🔋 Battery: [bold yellow]{battery.get('percentage', 100)}%[/bold yellow] | 📱 Termux:API: {'[green]Active[/green]' if has_api else '[yellow]Not Installed[/yellow]'}")
    console.print("Commands: Type your query, or type '[bold cyan]voice[/bold cyan]' for mic input, or '[bold red]exit[/bold red]'.\n")

    termux_vibrate(100)
    termux_speak(f"Jarvis mobile initialized for {Username}")

    while True:
        try:
            user_input = input(f"{Username} > ").strip()
            if not user_input:
                continue

            if user_input.lower() in ["exit", "quit", "bye"]:
                console.print(f"[bold yellow]{Assistantname}: Farewell {Username}![/bold yellow]")
                termux_speak("Goodbye")
                break

            # Voice command trigger
            if user_input.lower() in ["voice", "mic", "speak", "बोल्नुहोस्"]:
                if has_api:
                    spoken = termux_listen()
                    if spoken:
                        console.print(f"🎙️ You said: [italic cyan]{spoken}[/italic cyan]")
                        user_input = spoken
                    else:
                        console.print("[yellow]No speech detected. Please type your query.[/yellow]")
                        continue
                else:
                    console.print("[yellow]Termux:API not found. Install 'pkg install termux-api' for microphone voice input.[/yellow]")
                    continue

            print_status(f"{Assistantname} is thinking...")
            reply = ask_jarvis(user_input)
            print_jarvis(reply, title=Assistantname)
            termux_speak(reply)

        except (KeyboardInterrupt, EOFError):
            print("\nShutting down Jarvis mobile.")
            break


if __name__ == "__main__":
    main()
