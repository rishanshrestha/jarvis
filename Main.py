import os
import sys
import json
import logging
import asyncio
from dotenv import dotenv_values
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QThread, pyqtSignal

# Configure stdout encoding on Windows & fix asyncio pipe transport destructor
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

# -------------------------
# Suppress Chrome GCM logs
# -------------------------
os.environ["GOOGLE_API_KEY"] = "no"
os.environ["GOOGLE_DEFAULT_CLIENT_ID"] = "no"
os.environ["GOOGLE_DEFAULT_CLIENT_SECRET"] = "no"

# -------------------------
# Base Paths and Environment
# -------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

ENV_PATH = os.path.join(BASE_DIR, ".env")
env_vars = dotenv_values(ENV_PATH)
Username = env_vars.get("Username") or "User"
Assistantname = env_vars.get("Assistantname") or "Jarvis"

# -------------------------
# Modules
# -------------------------
from Frontend.GUI import (
    MainWindow,
    SetAssistantStatus,
    ShowTextToScreen,
    TempDirectoryPath,
    SetMicrophoneStatus,
    GetMicrophoneStatus,
    GetAssistantStatus,
    AnswerModifier,
    QueryModifier,
    GetSelectedLanguage,
)

def should_reply_in_nepali(query: str = "") -> bool:
    lang = GetSelectedLanguage().lower()
    if lang in ["ne", "nepali"]:
        return True
    if lang != "auto":
        return False
    return is_devanagari_nepali(query)

from Backend.Model import FirstLayerDMM
from Backend.RealtimeSearchEngine import RealtimeSearchEngine
from Backend.Automation import Automation
from Backend.SpeechToText import SpeechRecognition, close_driver
from Backend.Chatbot import ChatBot
from Backend.TextToSpeech import TextToSpeech, is_devanagari_nepali
from Backend.ImageGeneration import GenerateImages
from Backend.Agents import orchestrator
from Backend.RealtimeTrainer import (
    start_realtime_training, get_training_status,
    finetuner, knowledge_base, context_manager, write_metric
)

# -------------------------
# Logging setup
# -------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)

CHAT_LOG_FILE = os.path.join(BASE_DIR, "Data", "ChatLog.json")
USER_INPUT_FILE = TempDirectoryPath("UserInput.data")

# -------------------------
# Chat + File Utilities
# -------------------------
def ShowDefaultChatIfNoChats():
    os.makedirs(os.path.join(BASE_DIR, "Data"), exist_ok=True)
    if not os.path.exists(CHAT_LOG_FILE):
        with open(CHAT_LOG_FILE, "w", encoding="utf-8") as f:
            f.write("[]")

    try:
        with open(CHAT_LOG_FILE, "r", encoding="utf-8") as f:
            content = f.read().strip()
    except Exception:
        content = ""

    default_msg = (
        f"{Username}: Hello {Assistantname}, How are you?\n"
        f"{Assistantname} : Welcome {Username}. I am doing well. How may I help you?"
    )

    if len(content) < 5:
        with open(TempDirectoryPath("Database.data"), "w", encoding="utf-8") as dbf:
            dbf.write("")
        with open(TempDirectoryPath("Responses.data"), "w", encoding="utf-8") as rf:
            rf.write(default_msg)

def ReadChatLogJson():
    try:
        if os.path.exists(CHAT_LOG_FILE):
            with open(CHAT_LOG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return []

def RecordChatTurn(query: str, response: str):
    if os.path.exists(CHAT_LOG_FILE):
        with open(CHAT_LOG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    else:
        data = []
    if not isinstance(data, list):
        raise ValueError("Chat history must contain a JSON list.")
    data.extend([
        {"role": "user", "content": query},
        {"role": "assistant", "content": response},
    ])
    with open(CHAT_LOG_FILE, "w", encoding="utf-8") as f:
        json.dump(data[-80:], f, indent=4, ensure_ascii=False)

def ChatLogIntegration():
    data = ReadChatLogJson()
    formatted = ""
    for entry in data[-10:]:
        role = entry.get("role")
        msg = entry.get("content", "")
        if role == "user":
            formatted += f"{Username} : {msg}\n"
        elif role == "assistant":
            formatted += f"{Assistantname} : {msg}\n"

    try:
        with open(TempDirectoryPath("Database.data"), "w", encoding="utf-8") as f:
            f.write(AnswerModifier(formatted))
    except Exception:
        pass

def ShowChatsOnGUI():
    try:
        db_path = TempDirectoryPath("Database.data")
        if os.path.exists(db_path):
            with open(db_path, "r", encoding="utf-8") as f:
                data = f.read()
            if len(data) > 0:
                with open(TempDirectoryPath("Responses.data"), "w", encoding="utf-8") as f:
                    f.write(data)
    except Exception:
        pass

def InitialExecution():
    os.makedirs(TempDirectoryPath(""), exist_ok=True)
    SetMicrophoneStatus("True")
    SetAssistantStatus("Jarvis is Ready")
    ShowDefaultChatIfNoChats()
    ChatLogIntegration()
    ShowChatsOnGUI()
    # Reset UserInput.data
    try:
        with open(USER_INPUT_FILE, "w", encoding="utf-8") as f:
            f.write("")
    except Exception:
        pass
    # Start real-time training pipeline
    try:
        start_realtime_training(interval_seconds=180)  # Collect every 3 min
        logging.info("[RealtimeTrainer] Training pipeline started.")
    except Exception as e:
        logging.warning(f"[RealtimeTrainer] Could not start: {e}")

# -------------------------
# Core Assistant Worker
# -------------------------
class AssistantWorker(QThread):
    def __init__(self):
        super().__init__()
        self.running = True

    def run(self):
        logging.info("Jarvis Assistant Engine started.")
        while self.running:
            try:
                # 1. Check if user sent a query via GUI text input
                text_query = ""
                if os.path.exists(USER_INPUT_FILE):
                    try:
                        with open(USER_INPUT_FILE, "r", encoding="utf-8") as f:
                            text_query = f.read().strip()
                        if text_query:
                            with open(USER_INPUT_FILE, "w", encoding="utf-8") as f:
                                f.write("")
                    except Exception:
                        text_query = ""

                Query = ""
                if text_query:
                    Query = text_query
                    logging.info(f"[Text Input] {Username}: {Query}")
                elif GetMicrophoneStatus() == "True":
                    SetAssistantStatus("Listening...")
                    Query = SpeechRecognition(timeout_seconds=4.0)
                    if Query:
                        logging.info(f"[Voice Input] {Username}: {Query}")

                if not Query or not Query.strip():
                    if GetMicrophoneStatus() == "True":
                        if "Listening..." not in GetAssistantStatus():
                            SetAssistantStatus("Listening...")
                    else:
                        if "Mic Muted" not in GetAssistantStatus():
                            SetAssistantStatus("Available... (Mic Muted)")
                    self.msleep(300)
                    continue

                # Process Query
                ShowTextToScreen(f"{Username} : {Query}")
                SetAssistantStatus("Thinking...")

                # Autonomous Specialized AI Agent Check (Trends / Coder)
                agent_route = orchestrator.determine_route(Query)
                if agent_route == "nepal_news":
                    SetAssistantStatus("Researching Nepal...")
                    agent_res = orchestrator.nepal_agent.get_nepal_news(Query)
                    RecordChatTurn(Query, agent_res.output)
                    full_resp = f"[{agent_res.agent_name} // {agent_res.model_used}]\n\n{agent_res.output}"
                    ShowTextToScreen(f"{Assistantname} : {full_resp}")
                    SetAssistantStatus("Answering...")
                    TextToSpeech(agent_res.output)
                    SetAssistantStatus("Available...")
                    continue

                elif agent_route == "forecast":
                    SetAssistantStatus("Forecasting...")
                    agent_res = orchestrator.forecast_agent.generate_forecast(Query)
                    RecordChatTurn(Query, agent_res.output)
                    full_resp = f"[{agent_res.agent_name} // {agent_res.model_used}]\n\n{agent_res.output}"
                    ShowTextToScreen(f"{Assistantname} : {full_resp}")
                    SetAssistantStatus("Answering...")
                    TextToSpeech(agent_res.output)
                    SetAssistantStatus("Available...")
                    continue

                elif agent_route == "trends":
                    SetAssistantStatus("Analyzing Live Trends...")
                    agent_res = orchestrator.trends_agent.analyze_trends(Query)
                    RecordChatTurn(Query, agent_res.output)
                    logging.info(f"[{agent_res.agent_name} // {agent_res.model_used}]")
                    full_resp = f"[{agent_res.agent_name} // {agent_res.model_used}]\n\n{agent_res.output}"
                    ShowTextToScreen(f"{Assistantname} : {full_resp}")
                    SetAssistantStatus("Answering...")
                    TextToSpeech(agent_res.output)
                    SetAssistantStatus("Available...")
                    # Record training pair
                    try:
                        write_metric("ft_pairs", finetuner.pairs_collected)
                    except Exception:
                        pass
                    continue

                elif agent_route == "coder":
                    SetAssistantStatus("Coding & Computing...")
                    agent_res = orchestrator.coder_agent.solve_or_code(Query)
                    RecordChatTurn(Query, agent_res.output)
                    logging.info(f"[{agent_res.agent_name} // {agent_res.model_used}]")
                    full_resp = f"[{agent_res.agent_name} // {agent_res.model_used}]\n\n{agent_res.output}"
                    ShowTextToScreen(f"{Assistantname} : {full_resp}")
                    SetAssistantStatus("Answering...")
                    TextToSpeech(agent_res.output)
                    SetAssistantStatus("Available...")
                    try:
                        write_metric("ft_pairs", finetuner.pairs_collected)
                    except Exception:
                        pass
                    continue

                elif agent_route == "research":
                    SetAssistantStatus("Deep Researching...")
                    agent_res = orchestrator.research_agent.research(Query)
                    RecordChatTurn(Query, agent_res.output)
                    logging.info(f"[{agent_res.agent_name} // {agent_res.model_used}]")
                    full_resp = f"[{agent_res.agent_name} // {agent_res.model_used}]\n\n{agent_res.output}"
                    ShowTextToScreen(f"{Assistantname} : {full_resp}")
                    SetAssistantStatus("Answering...")
                    TextToSpeech(agent_res.output)
                    SetAssistantStatus("Available...")
                    try:
                        write_metric("ft_pairs", finetuner.pairs_collected)
                        kb_stats = knowledge_base.get_stats()
                        write_metric("knowledge_items",  kb_stats.get("total_knowledge_items", 0))
                        write_metric("conversations",    kb_stats.get("total_conversations", 0))
                        write_metric("categories",       kb_stats.get("categories", {}))
                    except Exception:
                        pass
                    continue

                # First Layer Decision Model
                try:
                    decisions = FirstLayerDMM(Query) or []
                    logging.info(f"Decision: {decisions}")
                except Exception as e:
                    logging.error(f"Decision error: {e}")
                    decisions = [f"general {Query}"]

                if not decisions:
                    decisions = [f"general {Query}"]

                # Process Decisions
                for decision in decisions:
                    if not isinstance(decision, str):
                        continue

                    # General Conversation
                    if decision.startswith("general"):
                        clean_q = decision.replace("general", "").strip()
                        if not clean_q:
                            clean_q = Query
                        SetAssistantStatus("Thinking...")
                        answer = ChatBot(QueryModifier(clean_q))
                        logging.info(f"{Assistantname}: {answer}")
                        ShowTextToScreen(f"{Assistantname} : {answer}")
                        SetAssistantStatus("Answering...")
                        TextToSpeech(answer)
                        # Auto fine-tune every conversation
                        try:
                            finetuner.add_pair(
                                user_input=clean_q,
                                assistant_output=answer,
                                route="general"
                            )
                            kb_stats = knowledge_base.get_stats()
                            write_metric("knowledge_items",  kb_stats.get("total_knowledge_items", 0))
                            write_metric("conversations",    kb_stats.get("total_conversations", 0))
                            write_metric("categories",       kb_stats.get("categories", {}))
                            write_metric("ft_pairs",         finetuner.pairs_collected)
                            write_metric("ft_size_kb",       finetuner.get_stats().get("dataset_size_kb", 0))
                        except Exception:
                            pass

                    # Realtime Web Search
                    elif decision.startswith("realtime"):
                        clean_q = decision.replace("realtime", "").strip()
                        if not clean_q:
                            clean_q = Query
                        SetAssistantStatus("Searching...")
                        answer = RealtimeSearchEngine(QueryModifier(clean_q))
                        RecordChatTurn(Query, answer)
                        logging.info(f"{Assistantname}: {answer}")
                        ShowTextToScreen(f"{Assistantname} : {answer}")
                        SetAssistantStatus("Answering...")
                        TextToSpeech(answer)
                        # Index into KB for future context
                        try:
                            knowledge_base.add_knowledge(
                                category="realtime_search",
                                title=clean_q[:100],
                                content=answer[:800],
                                source="RealtimeSearch"
                            )
                            finetuner.add_pair(
                                user_input=clean_q,
                                assistant_output=answer,
                                route="realtime"
                            )
                            write_metric("ft_pairs", finetuner.pairs_collected)
                        except Exception:
                            pass

                    # Image Generation
                    elif decision.startswith("generate image"):
                        prompt = decision.replace("generate image", "").strip()
                        is_nepali = should_reply_in_nepali(Query + " " + prompt)
                        SetAssistantStatus("तस्विर बनाउँदै..." if is_nepali else "Generating image...")
                        ack = f"हजुरको लागि {prompt} को तस्विर बनाइँदैछ।" if is_nepali else f"Generating image for {prompt}, sir."
                        ShowTextToScreen(f"{Assistantname} : {ack}")
                        TextToSpeech(ack)
                        GenerateImages(prompt)
                        done = "तस्विर तयार भयो, हजुर।" if is_nepali else "Here are the generated images, sir."
                        RecordChatTurn(Query, done)
                        ShowTextToScreen(f"{Assistantname} : {done}")
                        TextToSpeech(done)

                    # Automation Tasks (open, close, play, system, content, google search, youtube search)
                    elif any(decision.startswith(k) for k in ["open", "close", "play", "system", "content", "google search", "youtube search"]):
                        is_nepali = should_reply_in_nepali(Query)
                        SetAssistantStatus("कार्य गरिँदैछ..." if is_nepali else "Executing task...")
                        try:
                            asyncio.run(Automation([decision]))
                            resp = f"आदेश सम्पन्न भयो हजुर! ({decision})" if is_nepali else f"Done, sir! Executed: {decision}"
                        except Exception as auto_err:
                            resp = f"त्रुटि: {auto_err}" if is_nepali else f"Task execution error: {auto_err}"
                        RecordChatTurn(Query, resp)
                        ShowTextToScreen(f"{Assistantname} : {resp}")
                        SetAssistantStatus("Answering...")
                        TextToSpeech(resp)

                    # Exit
                    elif "exit" in decision:
                        is_nepali = should_reply_in_nepali(Query)
                        farewell = "अलविदा हजुर, सिस्टम बन्द हुँदैछ।" if is_nepali else "Goodbye sir, shutting down systems."
                        RecordChatTurn(Query, farewell)
                        ShowTextToScreen(f"{Assistantname} : {farewell}")
                        SetAssistantStatus("Shutting down...")
                        TextToSpeech(farewell)
                        close_driver()
                        self.running = False
                        QApplication.quit()
                        return

                SetAssistantStatus("Available...")

            except Exception as loop_err:
                logging.error(f"Assistant Loop error: {loop_err}")
                self.msleep(500)

    def stop(self):
        self.running = False
        self.wait(1000)

# -------------------------
# Entrypoint
# -------------------------
if __name__ == "__main__":
    InitialExecution()
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()

    # Start assistant worker thread
    worker = AssistantWorker()
    worker.start()

    def on_quit():
        worker.stop()
        close_driver()

    app.aboutToQuit.connect(on_quit)
    sys.exit(app.exec_())
