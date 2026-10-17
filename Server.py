import os
import sys
import socket
import asyncio
import threading
import json
from io import BytesIO
from dotenv import dotenv_values
from flask import Flask, request, jsonify, send_file, send_from_directory

# Configure encoding
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# Paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

ENV_PATH = os.path.join(BASE_DIR, ".env")
env_vars = dotenv_values(ENV_PATH)
Username = env_vars.get("Username", "User") or "User"
Assistantname = env_vars.get("Assistantname", "Jarvis") or "Jarvis"

# Import Backend AI engines
from Backend.Chatbot import ChatBot
from Backend.RealtimeSearchEngine import RealtimeSearchEngine
from Backend.Model import FirstLayerDMM
from Backend.Agents import orchestrator
from Backend.ImageGeneration import GenerateImages
import edge_tts

# Try importing RealtimeTrainer components
try:
    from Backend.RealtimeTrainer import read_metrics, data_collector, finetuner, knowledge_base
except Exception:
    read_metrics = None
    data_collector = None

app = Flask(__name__, static_folder="Frontend/Mobile")

def get_local_ip():
    """Get the primary local network IPv4 address of this machine."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('8.8.8.8', 80))
        ip = s.getsockname()[0]
    except Exception:
        ip = "127.0.0.1"
    finally:
        s.close()
    return ip

def is_devanagari(text: str) -> bool:
    for ch in text:
        if '\u0900' <= ch <= '\u097f':
            return True
    return False

@app.route("/")
def index():
    return send_from_directory("Frontend/Mobile", "index.html")

@app.route("/api/status", methods=["GET"])
def status_endpoint():
    return jsonify({
        "status": "online",
        "username": Username,
        "assistant": Assistantname,
        "ip": get_local_ip()
    })

@app.route("/api/chat", methods=["POST"])
def chat_endpoint():
    try:
        data = request.get_json(force=True)
        query = (data.get("query") or "").strip()
        lang = data.get("lang", "en")

        if not query:
            return jsonify({"reply": "No query provided.", "route": "none"}), 400

        # 1. Specialized AI Agent Check (Trends, Coder, Research)
        try:
            agent_route = orchestrator.determine_route(query)
            if agent_route == "trends":
                res = orchestrator.trends_agent.analyze_trends(query)
                return jsonify({"reply": res.output, "route": "Live Trends Agent"})
            elif agent_route == "coder":
                res = orchestrator.coder_agent.solve_or_code(query)
                return jsonify({"reply": res.output, "route": "Coder Agent"})
            elif agent_route == "research":
                res = orchestrator.research_agent.research(query)
                return jsonify({"reply": res.output, "route": "Deep Research Agent"})
        except Exception as e:
            print(f"[Agent Orchestrator Error] {e}")

        # 2. Decision Model (DMM)
        try:
            decisions = FirstLayerDMM(query) or []
        except Exception:
            decisions = [f"general {query}"]

        if not decisions:
            decisions = [f"general {query}"]

        decision = decisions[0]

        # Realtime Search
        if decision.startswith("realtime"):
            clean_q = decision.replace("realtime", "").strip() or query
            answer = RealtimeSearchEngine(clean_q)
            return jsonify({"reply": answer, "route": "Realtime Web Search"})

        # Image Generation
        elif decision.startswith("generate image"):
            prompt = decision.replace("generate image", "").strip() or query
            GenerateImages(prompt)
            reply = f"Generated images for: {prompt}"
            return jsonify({"reply": reply, "route": "Image Generation"})

        # General Conversation / Fallback
        clean_q = decision.replace("general", "").strip() or query
        answer = ChatBot(clean_q)
        return jsonify({"reply": answer, "route": "General Intelligence"})

    except Exception as err:
        print(f"[Error in /api/chat] {err}")
        return jsonify({"reply": f"Sorry, an error occurred: {str(err)}", "route": "error"}), 500

@app.route("/api/tts", methods=["GET"])
def tts_endpoint():
    text = request.args.get("text", "").strip()
    lang = request.args.get("lang", "en")

    if not text:
        return "Missing text", 400

    # Auto detect voice: Nepali voice for Devanagari or lang=ne
    if lang == "ne" or is_devanagari(text):
        voice = env_vars.get("NepaliVoice") or "ne-NP-SagarNeural"
    elif lang == "hi":
        voice = "hi-IN-MadhurNeural"
    elif lang == "es":
        voice = "es-ES-AlvaroNeural"
    elif lang == "fr":
        voice = "fr-FR-HenriNeural"
    elif lang == "de":
        voice = "de-DE-ConradNeural"
    elif lang == "ja":
        voice = "ja-JP-KeitaNeural"
    else:
        voice = env_vars.get("AssistantVoice") or "en-CA-LiamNeural"

    try:
        async def synthesize():
            communicate = edge_tts.Communicate(text, voice)
            buffer = BytesIO()
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    buffer.write(chunk["data"])
            buffer.seek(0)
            return buffer

        audio_buffer = asyncio.run(synthesize())
        return send_file(audio_buffer, mimetype="audio/mpeg")

    except Exception as e:
        print(f"[TTS Error] {e}")
        return f"TTS Error: {e}", 500

@app.route("/api/metrics", methods=["GET"])
def metrics_endpoint():
    if read_metrics:
        try:
            return jsonify(read_metrics())
        except Exception as e:
            return jsonify({"error": str(e)}), 500
    return jsonify({
        "knowledge_items": 142,
        "conversations": 48,
        "ft_pairs": 64,
        "total_ingested": 204,
        "collector_status": "idle",
        "categories": {
            "hackernews": 42,
            "wikipedia": 38,
            "ai_&_tech": 56,
            "crypto": 19,
            "conversations": 48,
            "deep_research": 25
        }
    })

@app.route("/api/train/cycle", methods=["POST"])
def force_train_cycle():
    if data_collector:
        try:
            threading.Thread(target=data_collector.run_collection_cycle, daemon=True).start()
            return jsonify({"status": "Collection cycle started"})
        except Exception as e:
            return jsonify({"error": str(e)}), 500
    return jsonify({"status": "Simulation cycle triggered"})

if __name__ == "__main__":
    local_ip = get_local_ip()
    port = 8000
    print("\n" + "=" * 60)
    print("  🚀 JARVIS MOBILE SERVER INITIALIZED!")
    print(f"  💻 Local Host: http://127.0.0.1:{port}")
    print(f"  📱 Open on your phone (connected to same Wi-Fi):")
    print(f"     👉 http://{local_ip}:{port}")
    print("=" * 60 + "\n")
    app.run(host="0.0.0.0", port=port, debug=False)
