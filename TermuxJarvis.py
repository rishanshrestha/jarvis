#!/usr/bin/env python3
"""
JARVIS for Termux (Android Standalone Edition)
Runs directly on Android without requiring a PC.
"""

import os
import sys
import json
import subprocess
from dotenv import dotenv_values

# Try importing rich for terminal formatting, fallback to standard print
try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.markdown import Markdown
    console = Console()
    def print_jarvis(text, title="JARVIS"):
        console.print(Panel(Markdown(text), title=f"[bold cyan]{title}[/bold cyan]", border_style="cyan"))
    def print_status(text):
        console.print(f"[bold yellow]⚙ {text}[/bold yellow]")
except ImportError:
    class MockConsole:
        def print(self, text):
            print(text)
    console = MockConsole()
    def print_jarvis(text, title="JARVIS"):
        print(f"\n--- {title} ---\n{text}\n" + "-" * 20)
    def print_status(text):
        print(f"[i] {text}")

# Load environment variables
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_PATH = os.path.join(BASE_DIR, ".env")
env_vars = dotenv_values(ENV_PATH) if os.path.exists(ENV_PATH) else {}

Username = env_vars.get("Username") or os.environ.get("Username") or "Sir"
Assistantname = env_vars.get("Assistantname") or os.environ.get("Assistantname") or "Jarvis"
GroqAPIkey = env_vars.get("GroqAPIkey") or os.environ.get("GROQ_API_KEY")

if not GroqAPIkey:
    console.print("[bold red]No Groq API Key found in .env or environment![/bold red]")
    GroqAPIkey = input("Please enter your Groq API key: ").strip()

try:
    from groq import Groq
    client = Groq(api_key=GroqAPIkey)
except ImportError:
    console.print("[bold red]groq package not installed! Run: pip install groq[/bold red]")
    sys.exit(1)

GROQ_MODELS = ["openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b"]

# System Prompt with English & Nepali bilingual intelligence
SystemPrompt = f"""Hello, I am {Username}. You are {Assistantname}, a highly capable AI assistant running directly on my Android mobile device via Termux.
1. You are fully bilingual in English and Nepali (नेपाली).
2. If the user asks in Nepali (Devanagari or Romanized like 'k cha', 'namaste'), answer fluently and respectfully in Nepali (हजुर, नमस्ते).
3. If asked in English, answer in English.
4. Keep answers smart, accurate, concise, and mobile-friendly.
"""

conversation_history = [{"role": "system", "content": SystemPrompt}]

def speak_termux(text: str):
    """Voice output using Termux:API if available."""
    try:
        # Filter clean short text for speaking
        clean_text = text.replace("*", "").replace("#", "")[:250]
        subprocess.run(["termux-tts-speak", clean_text], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass

def ask_groq(prompt: str) -> str:
    conversation_history.append({"role": "user", "content": prompt})
    
    # Keep last 8 turns
    messages = [conversation_history[0]] + conversation_history[-8:]
    
    for model in GROQ_MODELS:
        try:
            res = client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=0.7,
                max_tokens=600
            )
            reply = res.choices[0].message.content
            conversation_history.append({"role": "assistant", "content": reply})
            return reply
        except Exception:
            continue
    return "Error communicating with Groq API. Please check your network connection or API quota."

def main_cli():
    console.print(f"\n[bold cyan]╔══════════════════════════════════════════════╗[/bold cyan]")
    console.print(f"[bold cyan]║      JARVIS MOBILE - TERMUX STANDALONE       ║[/bold cyan]")
    console.print(f"[bold cyan]║  Bilingual AI Assistant (English & Nepali)   ║[/bold cyan]")
    console.print(f"[bold cyan]╚══════════════════════════════════════════════╝[/bold cyan]\n")
    console.print(f"Logged in as: [bold green]{Username}[/bold green] | Assistant: [bold cyan]{Assistantname}[/bold cyan]")
    console.print("Type your message or 'exit' / 'quit' to close.\n")

    while True:
        try:
            user_input = input(f"{Username} > ").strip()
            if not user_input:
                continue
            if user_input.lower() in ["exit", "quit", "bye"]:
                console.print(f"[bold yellow]{Assistantname}: Goodbye {Username}![/bold yellow]")
                break
            
            print_status("Jarvis is thinking...")
            reply = ask_groq(user_input)
            print_jarvis(reply, title=Assistantname)
            speak_termux(reply)
            
        except (KeyboardInterrupt, EOFError):
            print("\nShutting down.")
            break

if __name__ == "__main__":
    main_cli()
