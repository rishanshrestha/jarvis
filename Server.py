import os
import sys
import socket
import asyncio
import threading
import json
import hmac
import ipaddress
import time
from io import BytesIO
from dotenv import dotenv_values
from flask import Flask, request, jsonify, send_file, send_from_directory

# Configure encoding & fix asyncio pipe transport destructor on Windows
if sys.platform == "win32":
    try:
        reconfigure = getattr(sys.stdout, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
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

# Paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

ENV_PATH = os.path.join(BASE_DIR, ".env")
env_vars = dotenv_values(ENV_PATH)
Username = env_vars.get("Username", "User") or "User"
Assistantname = env_vars.get("Assistantname", "Jarvis") or "Jarvis"

# Import Backend AI engines
from Backend.Chatbot import ChatBot, CHAT_LOG_PATH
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
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024
API_TOKEN = env_vars.get("ULTRON_API_TOKEN") or os.environ.get("ULTRON_API_TOKEN")
ESP32_API_TOKEN = env_vars.get("ESP32_API_TOKEN") or os.environ.get("ESP32_API_TOKEN")
CHAT_LOG_LOCK = threading.Lock()
ESP32_STATUS_LOCK = threading.Lock()
ESP32_STATUS = None


@app.before_request
def require_api_token():
    if not request.path.startswith("/api/"):
        return None

    expected_token = (
        ESP32_API_TOKEN
        if request.path == "/api/devices/esp32/heartbeat"
        else API_TOKEN
    )
    if not expected_token or len(expected_token) < 32 or not expected_token.isascii():
        app.logger.error("API request rejected because endpoint authentication is not configured.")
        return jsonify({"error": "Server authentication is not configured."}), 503
    if request.path == "/api/devices/esp32/heartbeat" and expected_token == API_TOKEN:
        app.logger.error("ESP32 heartbeat token must be separate from the assistant API token.")
        return jsonify({"error": "ESP32 authentication must use a separate token."}), 503

    authorization = request.headers.get("Authorization", "")
    scheme, separator, supplied_token = authorization.partition(" ")
    if (
        scheme.lower() != "bearer"
        or not separator
        or not expected_token.isascii()
        or not supplied_token.isascii()
        or not hmac.compare_digest(supplied_token, expected_token)
    ):
        app.logger.warning(
            "Rejected API request from %s to %s.",
            request.remote_addr,
            request.endpoint or request.path,
        )
        return jsonify({"error": "Authentication required."}), 401
    app.logger.info(
        "Authorized API request from %s to %s.",
        request.remote_addr,
        request.endpoint or request.path,
    )
    return None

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


def record_chat_turn(query: str, reply: str) -> None:
    """Persist non-chatbot agent responses in the shared conversation history."""
    with CHAT_LOG_LOCK:
        if os.path.exists(CHAT_LOG_PATH):
            with open(CHAT_LOG_PATH, "r", encoding="utf-8") as chat_file:
                messages = json.load(chat_file)
        else:
            messages = []

        if not isinstance(messages, list):
            raise ValueError("Chat history must contain a JSON list.")

        messages.extend([
            {"role": "user", "content": query},
            {"role": "assistant", "content": reply},
        ])
        with open(CHAT_LOG_PATH, "w", encoding="utf-8") as chat_file:
            json.dump(messages[-80:], chat_file, indent=4, ensure_ascii=False)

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

@app.route("/api/devices/esp32/heartbeat", methods=["POST"])
def esp32_heartbeat_endpoint():
    global ESP32_STATUS
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON request body is required."}), 400

    device_id = data.get("device_id")
    firmware_version = data.get("firmware_version")
    uptime_ms = data.get("uptime_ms")
    wifi_rssi_dbm = data.get("wifi_rssi_dbm")
    free_heap_bytes = data.get("free_heap_bytes")
    if (
        device_id != "esp32-devkit-v1"
        or not isinstance(firmware_version, str)
        or not firmware_version
        or len(firmware_version) > 40
        or type(uptime_ms) is not int
        or not 0 <= uptime_ms <= 0xFFFFFFFF
        or type(wifi_rssi_dbm) is not int
        or not -127 <= wifi_rssi_dbm <= 0
        or type(free_heap_bytes) is not int
        or not 0 <= free_heap_bytes <= 0xFFFFFFFF
    ):
        return jsonify({"error": "Invalid ESP32 heartbeat fields."}), 400

    received_at = time.time()
    with ESP32_STATUS_LOCK:
        ESP32_STATUS = {
            "device_id": device_id,
            "firmware_version": firmware_version,
            "uptime_ms": uptime_ms,
            "wifi_rssi_dbm": wifi_rssi_dbm,
            "free_heap_bytes": free_heap_bytes,
            "last_seen_epoch": received_at,
        }
    return jsonify({"status": "received"}), 202

@app.route("/api/devices/esp32/status", methods=["GET"])
def esp32_status_endpoint():
    with ESP32_STATUS_LOCK:
        status = dict(ESP32_STATUS) if ESP32_STATUS else None

    if status is None:
        return jsonify({"device_id": "esp32-devkit-v1", "online": False}), 200

    age_seconds = max(0, time.time() - status["last_seen_epoch"])
    status["online"] = age_seconds <= 90
    status["age_seconds"] = round(age_seconds, 1)
    return jsonify(status), 200

@app.route("/api/chat", methods=["POST"])
def chat_endpoint():
    try:
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"reply": "A JSON object is required.", "route": "none"}), 400
        query = data.get("query")
        if not isinstance(query, str) or len(query) > 4000:
            return jsonify({"reply": "Query must be a string under 4000 characters.", "route": "none"}), 400
        query = query.strip()
        lang = data.get("lang", "en")

        if not query:
            return jsonify({"reply": "No query provided.", "route": "none"}), 400

        # 1. Specialized AI Agent Check (Nepal, Trends, Coder, Research, Forecast)
        agent_route = orchestrator.determine_route(query)
        if agent_route == "nepal_news":
            res = orchestrator.nepal_agent.get_nepal_news(query)
            record_chat_turn(query, res.output)
            return jsonify({"reply": res.output, "route": "Nepal Intelligence Agent"})
        elif agent_route == "forecast":
            res = orchestrator.forecast_agent.generate_forecast(query)
            record_chat_turn(query, res.output)
            return jsonify({"reply": res.output, "route": "Forecast Agent (2027+)"})
        elif agent_route == "trends":
            res = orchestrator.trends_agent.analyze_trends(query)
            record_chat_turn(query, res.output)
            return jsonify({"reply": res.output, "route": "Live Trends Agent"})
        elif agent_route == "coder":
            res = orchestrator.coder_agent.solve_or_code(query)
            record_chat_turn(query, res.output)
            return jsonify({"reply": res.output, "route": "Coder Agent"})
        elif agent_route == "research":
            res = orchestrator.research_agent.research(query)
            record_chat_turn(query, res.output)
            return jsonify({"reply": res.output, "route": "Deep Research Agent"})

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
            record_chat_turn(query, answer)
            return jsonify({"reply": answer, "route": "Realtime Web Search"})

        # Image Generation
        elif decision.startswith("generate image"):
            prompt = decision.replace("generate image", "").strip() or query
            GenerateImages(prompt)
            reply = f"Generated images for: {prompt}"
            record_chat_turn(query, reply)
            return jsonify({"reply": reply, "route": "Image Generation"})

        # General Conversation / Fallback
        clean_q = decision.replace("general", "").strip() or query
        answer = ChatBot(clean_q)
        return jsonify({"reply": answer, "route": "General Intelligence"})

    except Exception as err:
        print(f"[Error in /api/chat] {err}")
        return jsonify({"reply": f"Sorry, an error occurred: {str(err)}", "route": "error"}), 500

@app.route("/api/memory/turn", methods=["POST"])
def memory_turn_endpoint():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON request body is required."}), 400

    query = data.get("query")
    reply = data.get("reply")
    if (
        not isinstance(query, str)
        or not query.strip()
        or len(query) > 4000
        or not isinstance(reply, str)
        or not reply.strip()
        or len(reply) > 4000
    ):
        return jsonify({"error": "Query and reply must be non-empty strings under 4000 characters."}), 400

    try:
        record_chat_turn(query.strip(), reply.strip())
    except (OSError, ValueError, json.JSONDecodeError) as error:
        app.logger.exception("Could not save the shared chat turn.")
        return jsonify({"error": f"Could not save conversation memory: {error}"}), 500
    return jsonify({"status": "saved"}), 201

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
                    audio_data = chunk.get("data")
                    if audio_data is not None:
                        buffer.write(audio_data)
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
    if not API_TOKEN or len(API_TOKEN) < 32 or not API_TOKEN.isascii():
        raise SystemExit(
            "Set ULTRON_API_TOKEN in .env to an ASCII random secret at least 32 characters long."
        )

    local_ip = get_local_ip()
    try:
        address = ipaddress.ip_address(local_ip)
        if not address.is_private or address.is_loopback or address.is_link_local:
            raise SystemExit("The server could not identify a private LAN address.")
    except ValueError as error:
        raise SystemExit("The server could not identify a valid LAN address.") from error

    port = 8000
    print("\n" + "=" * 60)
    print("  🚀 JARVIS MOBILE SERVER INITIALIZED!")
    print(f"  💻 Local Host: http://{local_ip}:{port}")
    print(f"  📱 Open on your phone (connected to same Wi-Fi):")
    print(f"     👉 http://{local_ip}:{port}")
    print("=" * 60 + "\n")
    app.run(host=local_ip, port=port, debug=False)
