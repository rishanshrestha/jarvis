import os
import sys
import math
import time
import threading
from datetime import datetime
from dotenv import dotenv_values

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QStackedWidget,
    QVBoxLayout, QHBoxLayout, QGridLayout, QPushButton, QFrame, QLabel,
    QLineEdit, QScrollArea, QGraphicsDropShadowEffect, QSizePolicy, QMenu, QAction
)
from PyQt5.QtGui import (
    QIcon, QPainter, QMovie, QColor, QPen, QBrush, QFont,
    QPixmap, QMouseEvent, QRadialGradient, QLinearGradient,
    QPainterPath, QPolygonF
)
from PyQt5.QtCore import Qt, QSize, QTimer, QPointF, QRectF

# ------------------ Paths & Environment ------------------
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV_PATH = os.path.join(BASE_DIR, ".env")
env_vars = dotenv_values(ENV_PATH)
Username = env_vars.get("Username", "User") or "User"
Assistantname = env_vars.get("Assistantname", "Jarvis") or "Jarvis"

TempDirPath = os.path.join(BASE_DIR, "Frontend", "Files")
GraphicsDirPath = os.path.join(BASE_DIR, "Frontend", "Graphics")
os.makedirs(TempDirPath, exist_ok=True)

# ------------------ Supported Languages Configuration ------------------
SUPPORTED_LANGUAGES = [
    {
        "code": "ne",
        "short": "🇳🇵 NE",
        "label": "🇳🇵 NEPALI",
        "full": "🇳🇵 NEPALI (नेपाली)",
        "color": "#10b981",
        "bg": "#14281e",
        "ack": "हजुर, अब म नेपालीमा मात्र कुरा गर्नेछु।"
    },
    {
        "code": "en",
        "short": "🌐 EN",
        "label": "🌐 ENGLISH",
        "full": "🌐 ENGLISH (English)",
        "color": "#38bdf8",
        "bg": "#162438",
        "ack": "Language locked to English, sir. I will now speak strictly in English."
    },
    {
        "code": "hi",
        "short": "🇮🇳 HI",
        "label": "🇮🇳 HINDI",
        "full": "🇮🇳 HINDI (हिन्दी)",
        "color": "#f59e0b",
        "bg": "#2d2010",
        "ack": "नमस्ते, अब मैं केवल हिन्दी में बात करूँगा।"
    },
    {
        "code": "es",
        "short": "🇪🇸 ES",
        "label": "🇪🇸 SPANISH",
        "full": "🇪🇸 SPANISH (Español)",
        "color": "#fb923c",
        "bg": "#2d1a10",
        "ack": "Modo español activado, señor."
    },
    {
        "code": "fr",
        "short": "🇫🇷 FR",
        "label": "🇫🇷 FRENCH",
        "full": "🇫🇷 FRENCH (Français)",
        "color": "#60a5fa",
        "bg": "#172554",
        "ack": "Mode français activé, monsieur."
    },
    {
        "code": "de",
        "short": "🇩🇪 DE",
        "label": "🇩🇪 GERMAN",
        "full": "🇩🇪 GERMAN (Deutsch)",
        "color": "#fbbf24",
        "bg": "#292518",
        "ack": "Sprache auf Deutsch eingestellt, mein Herr."
    },
    {
        "code": "ja",
        "short": "🇯🇵 JA",
        "label": "🇯🇵 JAPANESE",
        "full": "🇯🇵 JAPANESE (日本語)",
        "color": "#f43f5e",
        "bg": "#30131b",
        "ack": "日本語モードが有効になりました。"
    },
    {
        "code": "auto",
        "short": "⚡ AUTO",
        "label": "⚡ AUTO",
        "full": "⚡ AUTO (Smart Detect)",
        "color": "#c084fc",
        "bg": "#201830",
        "ack": "Auto language detection active."
    },
]

def TriggerLanguageAcknowledgement(code: str):
    """Play a spoken acknowledgement when user changes language."""
    for item in SUPPORTED_LANGUAGES:
        if item["code"] == code:
            ack_text = item["ack"]
            def _speak():
                try:
                    from Backend.TextToSpeech import TextToSpeech
                    TextToSpeech(ack_text)
                except Exception:
                    pass
            threading.Thread(target=_speak, daemon=True, name="LangAck").start()
            break

def SetSelectedLanguage(lang: str, speak_ack: bool = True):
    try:
        with open(TempDirectoryPath('Language.data'), "w", encoding='utf-8') as f:
            f.write(lang)
        if speak_ack:
            TriggerLanguageAcknowledgement(lang)
    except Exception as e:
        print(f"Error writing language: {e}")

def GetSelectedLanguage() -> str:
    try:
        p = TempDirectoryPath('Language.data')
        if os.path.exists(p):
            with open(p, "r", encoding='utf-8') as f:
                val = f.read().strip()
                if val:
                    return val
    except Exception:
        pass
    return "auto"

def GetLanguageInfo(code: str) -> dict:
    code_norm = code.lower()
    for item in SUPPORTED_LANGUAGES:
        if item["code"] == code_norm or (code_norm.startswith(item["code"]) and item["code"] != "auto"):
            return item
    return SUPPORTED_LANGUAGES[-1]  # Auto default

# ------------------ Utility Functions ------------------
def GraphicsDirectoryPath(filename):
    p = os.path.join(GraphicsDirPath, filename)
    if os.path.exists(p):
        return p
    if " " in filename:
        alt = os.path.join(GraphicsDirPath, filename.replace(" ", ""))
        if os.path.exists(alt):
            return alt
    else:
        alt = os.path.join(GraphicsDirPath, filename.replace("2", " 2"))
        if os.path.exists(alt):
            return alt
    return p

def TempDirectoryPath(filename):
    return os.path.join(TempDirPath, filename)

def AnswerModifier(Answer):
    lines = Answer.split('\n')
    non_empty_lines = [line for line in lines if line.strip()]
    return '\n'.join(non_empty_lines)

def QueryModifier(Query):
    if not Query or not Query.strip():
        return ""
    q = Query.strip()

    # Devanagari / Nepali handling
    if any('\u0900' <= ch <= '\u097f' for ch in q):
        nepali_question_words = ["के", "को", "कहाँ", "कहिले", "किन", "कुन", "कस्तो", "कसरी", "हौ"]
        if any(w in q for w in nepali_question_words):
            if not q.endswith("?"):
                q = q.rstrip("।!.") + "?"
        else:
            if not q.endswith(("।", "?", "!")):
                q = q.rstrip(".") + "।"
        return q

    # English query handling
    new_query = q.lower()
    query_words = ["how", "what", "who", "where", "when", "why", "which", "whose", "whom", "can you", "what's", "where's", "how's"]
    if any(word + " " in new_query for word in query_words):
        new_query = new_query.rstrip('.!?') + "?"
    else:
        new_query = new_query.rstrip('.!?') + "."
    return new_query.capitalize()

def SetMicrophoneStatus(command):
    try:
        with open(TempDirectoryPath('Mic.data'), "w", encoding='utf-8') as file:
            file.write(str(command))
    except Exception as e:
        print(f"Error writing microphone status: {e}")

def GetMicrophoneStatus():
    try:
        with open(TempDirectoryPath('Mic.data'), "r", encoding='utf-8') as file:
            return file.read().strip()
    except Exception:
        return "True"

def SetAssistantStatus(Status):
    try:
        with open(TempDirectoryPath('Status.data'), "w", encoding='utf-8') as file:
            file.write(Status)
    except Exception as e:
        print(f"Error writing assistant status: {e}")

def GetAssistantStatus():
    try:
        if os.path.exists(TempDirectoryPath('Status.data')):
            with open(TempDirectoryPath('Status.data'), "r", encoding='utf-8') as file:
                return file.read().strip()
    except Exception:
        pass
    return "Jarvis is Ready"

def ShowTextToScreen(Text):
    try:
        with open(TempDirectoryPath('Responses.data'), "w", encoding='utf-8') as file:
            file.write(Text)
    except Exception as e:
        print(f"Error writing response: {e}")

def SendUserTextQuery(text):
    if not text or not text.strip():
        return
    try:
        with open(TempDirectoryPath('UserInput.data'), "w", encoding='utf-8') as file:
            file.write(text.strip())
    except Exception as e:
        print(f"Error writing user input: {e}")

# ------------------ Dynamic Futuristic Arc Reactor & HUD Widget ------------------
class JarvisArcReactorWidget(QWidget):
    """
    High-tech animated Arc Reactor HUD with real-time dynamic vector rendering,
    reactive audio visualizer waveforms, rotating segmented holographic rings,
    pulsing quantum core, and state-responsive animations at 60 FPS.
    Scales smoothly to both mobile phone and desktop window dimensions.
    """
    def __init__(self, size=320, compact=False, parent=None):
        super().__init__(parent)
        self.compact = compact
        self.base_size = size
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WA_Hover)

        # Animation states
        self.angle = 0.0
        self.angle2 = 0.0
        self.pulse = 0.0
        self.pulse_dir = 1
        self.tick_counter = 0

        # Frequency waveform bars (36 radial equalizer pins)
        self.num_bars = 36
        self.waveform_heights = [0.0] * self.num_bars

        # State detection
        self.current_state = "idle"  # idle, listening, thinking, answering, muted

        # High-performance rendering timer
        self.anim_timer = QTimer(self)
        self.anim_timer.timeout.connect(self.update_animation)
        self.anim_timer.start(25)  # 40 FPS

    def set_compact_mode(self, compact: bool, size: int = 220):
        self.compact = compact
        self.base_size = size
        self.setFixedSize(size, size)
        self.update()

    def set_status(self, status_text: str, mic_enabled: bool = True):
        status_lower = status_text.lower()
        if not mic_enabled or "muted" in status_lower:
            self.current_state = "muted"
        elif "listen" in status_lower:
            self.current_state = "listening"
        elif "think" in status_lower or "search" in status_lower or "generat" in status_lower or "analyz" in status_lower or "cod" in status_lower:
            self.current_state = "thinking"
        elif "answer" in status_lower or "speak" in status_lower or "execut" in status_lower:
            self.current_state = "answering"
        else:
            self.current_state = "idle"

    def update_animation(self):
        self.tick_counter += 1

        if self.current_state == "thinking":
            self.angle += 3.2
            self.angle2 -= 4.0
            pulse_speed = 0.08
        elif self.current_state == "listening":
            self.angle += 1.8
            self.angle2 -= 2.2
            pulse_speed = 0.06
        elif self.current_state == "answering":
            self.angle += 2.0
            self.angle2 -= 2.5
            pulse_speed = 0.07
        elif self.current_state == "muted":
            self.angle += 0.4
            self.angle2 -= 0.5
            pulse_speed = 0.02
        else:  # idle
            self.angle += 1.0
            self.angle2 -= 1.2
            pulse_speed = 0.035

        if self.angle >= 360:
            self.angle -= 360
        if self.angle2 <= -360:
            self.angle2 += 360

        # Harmonic breathing pulse
        self.pulse += pulse_speed * self.pulse_dir
        if self.pulse >= 1.0:
            self.pulse = 1.0
            self.pulse_dir = -1
        elif self.pulse <= 0.0:
            self.pulse = 0.0
            self.pulse_dir = 1

        # Simulate dynamic audio spectrum
        t = self.tick_counter * 0.1
        for i in range(self.num_bars):
            if self.current_state == "listening":
                val = (math.sin(t * 2.5 + i * 0.6) * 0.5 + 0.5) * 18.0 + math.sin(t * 5.0 + i) * 6.0
            elif self.current_state == "answering":
                val = (math.sin(t * 3.0 + i * 0.8) * 0.5 + 0.5) * 22.0 + math.cos(t * 6.0 + i * 1.5) * 8.0
            elif self.current_state == "thinking":
                val = (math.sin(t * 1.5 + i * 1.2) * 0.5 + 0.5) * 12.0
            elif self.current_state == "muted":
                val = 2.0
            else:  # idle breathing
                val = (math.sin(t * 0.8 + i * 0.3) * 0.5 + 0.5) * 6.0 + 2.0
            self.waveform_heights[i] = max(1.0, val)

        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)

        w = self.width()
        h = self.height()
        cx = w / 2.0
        cy = h / 2.0
        scale = min(w, h) / 340.0

        # State color selection
        if self.current_state == "muted":
            c_primary = QColor(239, 68, 68)     # Red
            c_secondary = QColor(249, 115, 22)  # Orange
            c_glow = QColor(239, 68, 68, 45)
        elif self.current_state == "thinking":
            c_primary = QColor(245, 158, 11)    # Amber
            c_secondary = QColor(0, 240, 255)   # Cyan
            c_glow = QColor(245, 158, 11, 60)
        elif self.current_state == "answering":
            c_primary = QColor(16, 185, 129)    # Emerald green
            c_secondary = QColor(0, 229, 255)   # Cyan
            c_glow = QColor(16, 185, 129, 65)
        elif self.current_state == "listening":
            c_primary = QColor(0, 229, 255)     # Electric cyan
            c_secondary = QColor(59, 130, 246)  # Electric blue
            c_glow = QColor(0, 229, 255, 80)
        else:  # idle
            c_primary = QColor(0, 210, 255)     # Sleek cyan
            c_secondary = QColor(37, 99, 235)   # Royal blue
            c_glow = QColor(0, 210, 255, 40)

        # 1. Subtle Outer Holographic Glow Aura
        aura_r = (145 + 15 * self.pulse) * scale
        glow_grad = QRadialGradient(cx, cy, aura_r)
        glow_grad.setColorAt(0.0, c_glow)
        glow_grad.setColorAt(0.7, QColor(c_glow.red(), c_glow.green(), c_glow.blue(), 15))
        glow_grad.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setBrush(QBrush(glow_grad))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(cx, cy), aura_r, aura_r)

        # 2. Outer Sci-Fi Target Reticle & Brackets
        if not self.compact:
            corner_r = 158 * scale
            p.setPen(QPen(QColor(c_primary.red(), c_primary.green(), c_primary.blue(), 70), 1.5))
            bracket_len = 16 * scale
            for angle_deg in [45, 135, 225, 315]:
                rad = math.radians(angle_deg)
                bx = cx + corner_r * math.cos(rad)
                by = cy + corner_r * math.sin(rad)
                p.drawLine(QPointF(bx - bracket_len, by), QPointF(bx + bracket_len, by))
                p.drawLine(QPointF(bx, by - bracket_len), QPointF(bx, by + bracket_len))

        # 3. Outer Segmented Rotating HUD Ring (Clockwise)
        outer_r = 135 * scale
        pen_outer = QPen(QColor(c_primary.red(), c_primary.green(), c_primary.blue(), 200), 2.5 * scale)
        p.setPen(pen_outer)
        p.setBrush(Qt.NoBrush)

        num_segments = 6
        seg_span = 42
        for seg in range(num_segments):
            start_angle = (seg * (360 / num_segments) + self.angle) % 360
            p.drawArc(
                QRectF(cx - outer_r, cy - outer_r, outer_r * 2, outer_r * 2),
                int(start_angle * 16),
                int(seg_span * 16)
            )

        # 4. Tech Graduation Tick Marks (36 ticks)
        tick_r1 = 120 * scale
        tick_r2_short = 126 * scale
        tick_r2_long = 130 * scale
        p.setPen(QPen(QColor(c_secondary.red(), c_secondary.green(), c_secondary.blue(), 160), 1.2 * scale))
        for i in range(36):
            rad = math.radians(i * 10 + self.angle * 0.4)
            r2 = tick_r2_long if i % 3 == 0 else tick_r2_short
            p.drawLine(
                QPointF(cx + tick_r1 * math.cos(rad), cy + tick_r1 * math.sin(rad)),
                QPointF(cx + r2 * math.cos(rad), cy + r2 * math.sin(rad))
            )

        # 5. Middle Counter-Rotating Dashed Ring
        mid_r = 105 * scale
        p.setPen(QPen(QColor(c_secondary.red(), c_secondary.green(), c_secondary.blue(), 180), 2.0 * scale))
        for seg in range(12):
            start_angle = (seg * 30 + self.angle2) % 360
            p.drawArc(
                QRectF(cx - mid_r, cy - mid_r, mid_r * 2, mid_r * 2),
                int(start_angle * 16),
                int(16 * 16)
            )

        # 6. Radial Audio Equalizer Waveform Pins
        wave_base_r = 75 * scale
        p.setPen(Qt.NoPen)
        for i in range(self.num_bars):
            rad = math.radians(i * (360.0 / self.num_bars) + self.angle * 0.2)
            h_bar = self.waveform_heights[i] * scale
            x1 = cx + wave_base_r * math.cos(rad)
            y1 = cy + wave_base_r * math.sin(rad)
            x2 = cx + (wave_base_r + h_bar) * math.cos(rad)
            y2 = cy + (wave_base_r + h_bar) * math.sin(rad)

            bar_color = QColor(c_primary.red(), c_primary.green(), c_primary.blue(), int(min(255, 140 + h_bar * 6)))
            p.setPen(QPen(bar_color, 2.2 * scale))
            p.drawLine(QPointF(x1, y1), QPointF(x2, y2))

        # 7. Inner Core Pulsing Energy Reactor
        core_r = (48 + 8 * self.pulse) * scale
        core_grad = QRadialGradient(cx, cy, core_r)
        core_grad.setColorAt(0.0, QColor(255, 255, 255, 255))
        core_grad.setColorAt(0.3, QColor(c_primary.red(), c_primary.green(), c_primary.blue(), 230))
        core_grad.setColorAt(0.7, QColor(c_secondary.red(), c_secondary.green(), c_secondary.blue(), 140))
        core_grad.setColorAt(1.0, QColor(0, 10, 30, 20))

        p.setBrush(QBrush(core_grad))
        p.setPen(QPen(QColor(c_primary.red(), c_primary.green(), c_primary.blue(), 220), 1.5 * scale))
        p.drawEllipse(QPointF(cx, cy), core_r, core_r)

        # 8. Central Arc Reactor Geometric Emblem
        emblem_r = 26 * scale
        emblem_angle = math.radians(self.angle * 1.5)
        points = []
        for v in range(3):
            v_rad = emblem_angle + v * (2 * math.pi / 3)
            points.append(QPointF(cx + emblem_r * math.cos(v_rad), cy + emblem_r * math.sin(v_rad)))
        p.setBrush(QBrush(QColor(11, 15, 25, 180)))
        p.setPen(QPen(QColor(255, 255, 255, 240), 2.0 * scale))
        p.drawPolygon(QPolygonF(points))

        # Center Bright Spark
        spark_r = 7 * scale
        p.setBrush(QBrush(QColor(255, 255, 255, 255)))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(cx, cy), spark_r, spark_r)

        # 9. Orbiting Quantum Nodes
        orbit_r = 92 * scale
        for node in range(3):
            n_rad = math.radians(self.angle * 2.2 + node * 120)
            nx = cx + orbit_r * math.cos(n_rad)
            ny = cy + orbit_r * math.sin(n_rad)
            p.setBrush(QBrush(QColor(255, 255, 255, 255)))
            p.drawEllipse(QPointF(nx, ny), 3.5 * scale, 3.5 * scale)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(c_primary.red(), c_primary.green(), c_primary.blue(), 180), 1.5 * scale))
            p.drawEllipse(QPointF(nx, ny), 6.5 * scale, 6.5 * scale)

        p.end()

# ------------------ Dynamic Island Component (Mobile OS) ------------------
class DynamicIslandWidget(QFrame):
    """
    Sleek Dynamic Island for the Mobile OS with real-time reactive state glow.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(130, 26)
        self.setStyleSheet(
            "QFrame { background-color: #000000; border: 1px solid #1e293b; border-radius: 13px; }"
        )
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 2, 8, 2)
        layout.setSpacing(6)

        self.led = QLabel("●")
        self.led.setStyleSheet("color: #00f0ff; font-size: 10px; background: transparent;")

        self.state_lbl = QLabel("JARVIS OS")
        self.state_lbl.setStyleSheet(
            "color: #38bdf8; font-size: 10px; font-weight: bold; background: transparent; letter-spacing: 1px;"
        )

        layout.addStretch()
        layout.addWidget(self.led)
        layout.addWidget(self.state_lbl)
        layout.addStretch()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_state)
        self.timer.start(100)

    def update_state(self):
        status = GetAssistantStatus().lower()
        mic = GetMicrophoneStatus() == "True"
        if not mic or "muted" in status:
            self.led.setStyleSheet("color: #ef4444; font-size: 10px; background: transparent;")
            self.state_lbl.setText("MUTED")
            self.state_lbl.setStyleSheet("color: #ef4444; font-size: 10px; font-weight: bold; background: transparent;")
        elif "listen" in status:
            self.led.setStyleSheet("color: #00f0ff; font-size: 10px; background: transparent;")
            self.state_lbl.setText("LISTENING")
            self.state_lbl.setStyleSheet("color: #00f0ff; font-size: 10px; font-weight: bold; background: transparent;")
        elif "think" in status or "search" in status or "analyz" in status:
            self.led.setStyleSheet("color: #f59e0b; font-size: 10px; background: transparent;")
            self.state_lbl.setText("THINKING")
            self.state_lbl.setStyleSheet("color: #f59e0b; font-size: 10px; font-weight: bold; background: transparent;")
        elif "answer" in status or "speak" in status:
            self.led.setStyleSheet("color: #10b981; font-size: 10px; background: transparent;")
            self.state_lbl.setText("SPEAKING")
            self.state_lbl.setStyleSheet("color: #10b981; font-size: 10px; font-weight: bold; background: transparent;")
        else:
            self.led.setStyleSheet("color: #38bdf8; font-size: 10px; background: transparent;")
            self.state_lbl.setText("JARVIS OS")
            self.state_lbl.setStyleSheet("color: #38bdf8; font-size: 10px; font-weight: bold; background: transparent;")

# ------------------ Mobile Status Bar (Top Chassis) ------------------
class MobileStatusBar(QWidget):
    """
    Mobile Smartphone Status Bar with Carrier (JARVIS 5G), Dynamic Island, Time, and Battery.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent_window = parent
        self.drag_position = None
        self.setFixedHeight(34)
        self.setStyleSheet("background-color: transparent;")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 4, 18, 4)

        # Left: Time & 5G
        left_box = QHBoxLayout()
        left_box.setSpacing(6)
        self.time_lbl = QLabel()
        self.time_lbl.setStyleSheet("color: #f1f5f9; font-size: 12px; font-weight: bold; background: transparent;")
        signal_lbl = QLabel("5G 📶")
        signal_lbl.setStyleSheet("color: #38bdf8; font-size: 11px; background: transparent;")
        left_box.addWidget(self.time_lbl)
        left_box.addWidget(signal_lbl)
        layout.addLayout(left_box)

        layout.addStretch()

        # Center: Dynamic Island
        self.dynamic_island = DynamicIslandWidget(self)
        layout.addWidget(self.dynamic_island)

        layout.addStretch()

        # Right: Wi-Fi & Battery
        right_box = QHBoxLayout()
        right_box.setSpacing(6)
        wifi_lbl = QLabel("🛜")
        wifi_lbl.setStyleSheet("color: #38bdf8; font-size: 12px; background: transparent;")
        battery_lbl = QLabel("100% 🔋")
        battery_lbl.setStyleSheet("color: #10b981; font-size: 11px; font-weight: bold; background: transparent;")
        right_box.addWidget(wifi_lbl)
        right_box.addWidget(battery_lbl)
        layout.addLayout(right_box)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_time)
        self.timer.start(1000)
        self.update_time()

    def update_time(self):
        self.time_lbl.setText(datetime.now().strftime("%H:%M"))

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self.drag_position = event.globalPos() - self.window().frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent):
        if event.buttons() == Qt.LeftButton and self.drag_position is not None:
            self.window().move(event.globalPos() - self.drag_position)
            event.accept()

# ------------------ Mobile Header Bar ------------------
class MobileHeaderBar(QWidget):
    """
    Sleek Mobile App Header Bar with OS Mode Toggle, Language Picker, and Window Controls.
    """
    def __init__(self, parent_window):
        super().__init__(parent_window)
        self.parent_window = parent_window
        self.drag_position = None
        self.setFixedHeight(44)
        self.setStyleSheet(
            "background-color: #090e1a; border-bottom: 1px solid #1e293b;"
        )
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 2, 14, 2)
        layout.setSpacing(8)

        # Brand
        brand_lbl = QLabel(f"⚡ {Assistantname.upper()} OS")
        brand_lbl.setStyleSheet("color: #38bdf8; font-size: 13px; font-weight: 800; background: transparent; letter-spacing: 1px;")
        layout.addWidget(brand_lbl)

        layout.addStretch()

        # Language Selector Button
        self.lang_btn = QPushButton()
        self.lang_btn.setCursor(Qt.PointingHandCursor)
        self.update_lang_btn()
        self.lang_btn.clicked.connect(self.open_language_menu)
        layout.addWidget(self.lang_btn)

        # Mode Switcher Button (Switch to Desktop OS)
        self.mode_btn = QPushButton("🖥️ Desktop")
        self.mode_btn.setCursor(Qt.PointingHandCursor)
        self.mode_btn.setStyleSheet(
            "QPushButton { background: #1e293b; color: #94a3b8; font-size: 11px; font-weight: 600; "
            "border: 1px solid #334155; border-radius: 8px; padding: 4px 8px; } "
            "QPushButton:hover { background: #334155; color: #ffffff; border-color: #00f0ff; }"
        )
        self.mode_btn.clicked.connect(self.toggle_mode)
        layout.addWidget(self.mode_btn)

        # Window Controls
        min_btn = QPushButton("─")
        min_btn.setCursor(Qt.PointingHandCursor)
        min_btn.setStyleSheet("QPushButton { background: transparent; color: #94a3b8; font-size: 13px; font-weight: bold; border: none; padding: 4px; } QPushButton:hover { color: #f1f5f9; }")
        min_btn.clicked.connect(lambda: self.window().showMinimized())
        layout.addWidget(min_btn)

        close_btn = QPushButton("✕")
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.setStyleSheet("QPushButton { background: transparent; color: #94a3b8; font-size: 13px; font-weight: bold; border: none; padding: 4px; } QPushButton:hover { color: #ef4444; }")
        close_btn.clicked.connect(lambda: self.window().close())
        layout.addWidget(close_btn)

    def update_lang_btn(self):
        curr = GetSelectedLanguage()
        info = GetLanguageInfo(curr)
        self.lang_btn.setText(info["short"])
        self.lang_btn.setToolTip(f"Active Language: {info['full']}\nClick to switch language")
        self.lang_btn.setStyleSheet(
            f"QPushButton {{ background: {info['bg']}; color: {info['color']}; font-size: 11px; font-weight: bold; "
            f"border: 1px solid {info['color']}; border-radius: 8px; padding: 4px 8px; }} "
            f"QPushButton:hover {{ background: {info['color']}; color: #070b14; }}"
        )

    def open_language_menu(self):
        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu { background-color: #0b1120; border: 1px solid #1e293b; border-radius: 8px; padding: 6px; } "
            "QMenu::item { color: #f1f5f9; font-size: 12px; font-weight: 500; padding: 6px 18px; border-radius: 6px; } "
            "QMenu::item:selected { background-color: #1e3a8a; color: #00f0ff; }"
        )
        for item in SUPPORTED_LANGUAGES:
            action = QAction(item["full"], self)
            action.triggered.connect(lambda _, code=item["code"]: self.select_language(code))
            menu.addAction(action)
        menu.exec_(self.lang_btn.mapToGlobal(self.lang_btn.rect().bottomLeft()))

    def select_language(self, code: str):
        SetSelectedLanguage(code, speak_ack=True)
        self.update_lang_btn()
        if hasattr(self.parent_window, "top_bar") and self.parent_window.top_bar:
            self.parent_window.top_bar.update_lang_btn_text()

    def toggle_mode(self):
        if hasattr(self.parent_window, "toggle_os_mode"):
            self.parent_window.toggle_os_mode()

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self.drag_position = event.globalPos() - self.window().frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent):
        if event.buttons() == Qt.LeftButton and self.drag_position is not None:
            self.window().move(event.globalPos() - self.drag_position)
            event.accept()

# ------------------ Mobile Bottom Navigation Bar ------------------
class MobileBottomNavBar(QWidget):
    """
    iOS / Android style bottom navigation bar with 4 tabs and bottom home gesture indicator.
    """
    def __init__(self, parent_window, stacked_widget):
        super().__init__(parent_window)
        self.parent_window = parent_window
        self.stacked_widget = stacked_widget
        self.setFixedHeight(68)
        self.setStyleSheet(
            "background-color: #090e1a; border-top: 1px solid #1e293b; "
            "border-bottom-left-radius: 36px; border-bottom-right-radius: 36px;"
        )
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(12, 6, 12, 6)
        main_layout.setSpacing(4)

        tabs_layout = QHBoxLayout()
        tabs_layout.setContentsMargins(0, 0, 0, 0)
        tabs_layout.setSpacing(8)

        self.tab_btns = []
        tab_defs = [
            ("⌂\nHUD", 0),
            ("💬\nChat", 1),
            ("🔥\nTrends", 2),
            ("🧠\nTrain", 3),
        ]
        for label, idx in tab_defs:
            btn = QPushButton(label)
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _, i=idx: self.switch_tab(i))
            tabs_layout.addWidget(btn)
            self.tab_btns.append(btn)

        main_layout.addLayout(tabs_layout)

        # Gesture Home Indicator Bar
        gesture_bar = QFrame()
        gesture_bar.setFixedSize(110, 4)
        gesture_bar.setStyleSheet("background-color: #475569; border-radius: 2px;")
        main_layout.addWidget(gesture_bar, alignment=Qt.AlignCenter)

        self.set_active_tab(0)

    def switch_tab(self, idx: int):
        self.set_active_tab(idx)
        self.stacked_widget.setCurrentIndex(idx)
        if hasattr(self.parent_window, "top_bar") and self.parent_window.top_bar:
            self.parent_window.top_bar.set_active_tab(idx)

    def set_active_tab(self, idx: int):
        active_style = (
            "QPushButton { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #1e3a8a, stop:1 #0284c7); "
            "color: #ffffff; font-size: 11px; font-weight: bold; border-radius: 8px; border: 1px solid #38bdf8; padding: 4px 6px; }"
        )
        train_active_style = (
            "QPushButton { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #6d28d9, stop:1 #9333ea); "
            "color: #ffffff; font-size: 11px; font-weight: bold; border-radius: 8px; border: 1px solid #a855f7; padding: 4px 6px; }"
        )
        idle_style = (
            "QPushButton { background-color: #0e1626; color: #94a3b8; font-size: 10px; font-weight: 500; "
            "border: 1px solid #1e293b; border-radius: 8px; padding: 4px 6px; } "
            "QPushButton:hover { background-color: #1e293b; color: #f1f5f9; }"
        )
        for i, btn in enumerate(self.tab_btns):
            if i == idx:
                btn.setStyleSheet(train_active_style if idx == 3 else active_style)
            else:
                btn.setStyleSheet(idle_style)

# ------------------ Chat Bubble Card Component ------------------
class ChatMessageCard(QFrame):
    """
    Modern glassmorphic message bubble with sender badge, timestamp,
    and distinct visual styles for User vs Jarvis.
    """
    def __init__(self, sender: str, text: str, is_user: bool, parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.NoFrame)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(4)

        # Header: Avatar/Tag + Timestamp
        header_layout = QHBoxLayout()
        header_layout.setSpacing(6)

        now_str = datetime.now().strftime("%H:%M")
        tag_label = QLabel(f"● {sender.upper()}")
        tag_label.setFont(QFont("Segoe UI", 9, QFont.Bold))

        time_label = QLabel(now_str)
        time_label.setFont(QFont("Segoe UI", 8))
        time_label.setStyleSheet("color: #64748b; background: transparent;")

        if is_user:
            tag_label.setStyleSheet("color: #93c5fd; background: transparent;")
            header_layout.addStretch()
            header_layout.addWidget(time_label)
            header_layout.addWidget(tag_label)
            self.setStyleSheet(
                "ChatMessageCard { "
                "  background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #1e3a8a, stop:1 #0284c7); "
                "  border-radius: 12px; "
                "  border: 1px solid rgba(56, 189, 248, 0.4); "
                "  margin-left: 40px; "
                "  margin-right: 4px; "
                "}"
            )
        else:
            tag_label.setStyleSheet("color: #00f0ff; background: transparent;")
            header_layout.addWidget(tag_label)
            header_layout.addWidget(time_label)
            header_layout.addStretch()
            self.setStyleSheet(
                "ChatMessageCard { "
                "  background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0d1527, stop:1 #111a2e); "
                "  border-radius: 12px; "
                "  border-left: 3px solid #00f0ff; "
                "  border-top: 1px solid #1e293b; "
                "  border-right: 1px solid #1e293b; "
                "  border-bottom: 1px solid #1e293b; "
                "  margin-left: 4px; "
                "  margin-right: 40px; "
                "}"
            )

        layout.addLayout(header_layout)

        # Message Body Text
        body_label = QLabel(text)
        body_label.setWordWrap(True)
        body_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        body_label.setFont(QFont("Segoe UI", 10))
        if is_user:
            body_label.setStyleSheet("color: #ffffff; background: transparent; padding: 2px;")
        else:
            body_label.setStyleSheet("color: #f1f5f9; background: transparent; padding: 2px; line-height: 140%;")

        layout.addWidget(body_label)

# ------------------ Chat Section Screen ------------------
class ChatSection(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent_window = parent
        self.seen_messages = set()
        self.initUI()

    def initUI(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(12, 10, 12, 10)
        main_layout.setSpacing(10)
        self.setStyleSheet("background-color: #070b14;")

        # Header Bar
        header_frame = QFrame()
        header_frame.setStyleSheet(
            "QFrame { background-color: #0d1527; border: 1px solid #1e293b; border-radius: 10px; padding: 6px 12px; }"
        )
        header_layout = QHBoxLayout(header_frame)
        header_layout.setContentsMargins(4, 2, 4, 2)

        self.mini_reactor = JarvisArcReactorWidget(size=36, compact=True)
        header_layout.addWidget(self.mini_reactor)

        status_box = QVBoxLayout()
        status_box.setSpacing(1)
        title_lbl = QLabel(f"{Assistantname} Intelligence Matrix")
        title_lbl.setStyleSheet("color: #38bdf8; font-size: 13px; font-weight: bold; background: transparent;")
        self.status_lbl = QLabel("Neural Link Active • Online")
        self.status_lbl.setStyleSheet("color: #94a3b8; font-size: 10px; background: transparent;")
        status_box.addWidget(title_lbl)
        status_box.addWidget(self.status_lbl)
        header_layout.addLayout(status_box)

        header_layout.addStretch()

        clear_btn = QPushButton("🗑 Clear")
        clear_btn.setCursor(Qt.PointingHandCursor)
        clear_btn.setStyleSheet(
            "QPushButton { background-color: #1e293b; color: #94a3b8; font-size: 11px; font-weight: 500; "
            "border: 1px solid #334155; border-radius: 6px; padding: 4px 8px; } "
            "QPushButton:hover { background-color: #ef4444; color: #ffffff; border-color: #ef4444; }"
        )
        clear_btn.clicked.connect(self.clear_chat)
        header_layout.addWidget(clear_btn)
        main_layout.addWidget(header_frame)

        # Scrollable Chat History
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.NoFrame)
        self.scroll_area.setStyleSheet(
            "QScrollArea { background-color: transparent; border: none; } "
            "QScrollBar:vertical { background: #070b14; width: 6px; margin: 0; border-radius: 3px; } "
            "QScrollBar::handle:vertical { background: #1e293b; min-height: 20px; border-radius: 3px; } "
            "QScrollBar::handle:vertical:hover { background: #00f0ff; } "
            "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }"
        )

        self.chat_container = QWidget()
        self.chat_container.setStyleSheet("background-color: transparent;")
        self.chat_layout = QVBoxLayout(self.chat_container)
        self.chat_layout.setContentsMargins(6, 6, 6, 6)
        self.chat_layout.setSpacing(10)
        self.chat_layout.addStretch()

        self.scroll_area.setWidget(self.chat_container)
        main_layout.addWidget(self.scroll_area, stretch=1)

        # Quick Suggestion Chips (Horizontal Scroll)
        chips_scroll = QScrollArea()
        chips_scroll.setWidgetResizable(True)
        chips_scroll.setFixedHeight(38)
        chips_scroll.setFrameShape(QFrame.NoFrame)
        chips_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        chips_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        chips_scroll.setStyleSheet("background: transparent; border: none;")

        chips_container = QWidget()
        chips_container.setStyleSheet("background: transparent;")
        chips_layout = QHBoxLayout(chips_container)
        chips_layout.setContentsMargins(0, 0, 0, 0)
        chips_layout.setSpacing(6)

        chips = [
            ("🇳🇵 नमस्ते", "नमस्ते, तिमी को हौ र के के गर्न सक्छौ?"),
            ("🇳🇵 आजको मौसम", "आजको मौसमको ताजा जानकारी के छ?"),
            ("🇳🇵 गीत बजाउ", "गीत बजाउ Nepali modern song"),
            ("🌐 Capabilities", "What can you do?"),
            ("🎨 Create Art", "Generate image of a futuristic cyberpunk city"),
            ("🎵 Play Music", "Open YouTube")
        ]
        for label, query in chips:
            chip_btn = QPushButton(label)
            chip_btn.setCursor(Qt.PointingHandCursor)
            chip_btn.setStyleSheet(
                "QPushButton { background: rgba(14, 22, 38, 0.9); color: #38bdf8; font-size: 10px; "
                "border: 1px solid #1e293b; border-radius: 10px; padding: 4px 10px; } "
                "QPushButton:hover { background: #0284c7; color: #ffffff; border-color: #38bdf8; }"
            )
            chip_btn.clicked.connect(lambda _, q=query: self.quick_send(q))
            chips_layout.addWidget(chip_btn)

        chips_scroll.setWidget(chips_container)
        main_layout.addWidget(chips_scroll)

        # Bottom Input Dock
        input_dock = QFrame()
        input_dock.setStyleSheet(
            "QFrame { background-color: #0d1527; border: 1px solid #1e293b; border-radius: 12px; padding: 4px 6px; }"
        )
        input_layout = QHBoxLayout(input_dock)
        input_layout.setContentsMargins(6, 4, 6, 4)
        input_layout.setSpacing(8)

        self.chat_mic_btn = QPushButton("🎤")
        self.chat_mic_btn.setCursor(Qt.PointingHandCursor)
        self.chat_mic_btn.setFixedSize(36, 36)
        self.chat_mic_btn.setStyleSheet(
            "QPushButton { background: #1e293b; color: #00f0ff; font-size: 15px; border: 1px solid #334155; border-radius: 8px; } "
            "QPushButton:hover { background: #00f0ff; color: #070b14; border-color: #00f0ff; }"
        )
        self.chat_mic_btn.clicked.connect(self.toggle_mic_from_chat)
        input_layout.addWidget(self.chat_mic_btn)

        self.input_field = QLineEdit()
        self.input_field.setPlaceholderText("Message Jarvis... (Enter to send)")
        self.input_field.setStyleSheet(
            "QLineEdit { background: transparent; color: #f1f5f9; font-size: 13px; border: none; padding: 4px; } "
            "QLineEdit:focus { color: #ffffff; }"
        )
        self.input_field.returnPressed.connect(self.handle_send)
        input_layout.addWidget(self.input_field, stretch=1)

        self.send_btn = QPushButton("🚀")
        self.send_btn.setCursor(Qt.PointingHandCursor)
        self.send_btn.setFixedSize(36, 36)
        self.send_btn.setStyleSheet(
            "QPushButton { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2563eb, stop:1 #06b6d4); "
            "color: #ffffff; font-size: 14px; font-weight: bold; border-radius: 8px; border: none; } "
            "QPushButton:hover { background: #0891b2; }"
        )
        self.send_btn.clicked.connect(self.handle_send)
        input_layout.addWidget(self.send_btn)

        main_layout.addWidget(input_dock)

        # Polling
        self.responses_file_path = TempDirectoryPath('Responses.data')
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.loadMessages)
        self.timer.timeout.connect(self.update_status_ui)
        self.timer.start(100)

    def toggle_mic_from_chat(self):
        curr = GetMicrophoneStatus() == "True"
        new_state = not curr
        SetMicrophoneStatus("True" if new_state else "False")
        if not new_state:
            SetAssistantStatus("Mic Muted (Click icon to enable)")
        else:
            SetAssistantStatus("Jarvis is Ready")

    def quick_send(self, query: str):
        self.input_field.setText(query)
        self.handle_send()

    def handle_send(self):
        text = self.input_field.text().strip()
        if text:
            self.add_message_card(Username, text, is_user=True)
            SendUserTextQuery(text)
            self.input_field.clear()

    def add_message_card(self, sender: str, text: str, is_user: bool):
        card = ChatMessageCard(sender, text, is_user=is_user)
        self.chat_layout.insertWidget(self.chat_layout.count() - 1, card)
        QTimer.singleShot(50, self.scroll_to_bottom)

    def scroll_to_bottom(self):
        vsb = self.scroll_area.verticalScrollBar()
        vsb.setValue(vsb.maximum())

    def clear_chat(self):
        while self.chat_layout.count() > 1:
            item = self.chat_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.seen_messages.clear()

    def loadMessages(self):
        try:
            if os.path.exists(self.responses_file_path):
                with open(self.responses_file_path, "r", encoding='utf-8') as file:
                    raw_data = file.read().strip()
                if not raw_data:
                    return

                lines = [line.strip() for line in raw_data.split('\n') if line.strip()]
                for line in lines:
                    if line in self.seen_messages:
                        continue
                    self.seen_messages.add(line)

                    if " : " in line:
                        parts = line.split(" : ", 1)
                        sender, content = parts[0].strip(), parts[1].strip()
                    elif ":" in line:
                        parts = line.split(":", 1)
                        sender, content = parts[0].strip(), parts[1].strip()
                    else:
                        sender, content = Assistantname, line

                    is_user = (sender.lower() == Username.lower())
                    self.add_message_card(sender, content, is_user=is_user)
        except Exception:
            pass

    def update_status_ui(self):
        status = GetAssistantStatus()
        mic_status = GetMicrophoneStatus() == "True"
        if status:
            self.status_lbl.setText(status)
        self.mini_reactor.set_status(status, mic_status)

        if mic_status:
            self.chat_mic_btn.setStyleSheet(
                "QPushButton { background: #1e293b; color: #00f0ff; font-size: 15px; border: 1px solid #00f0ff; border-radius: 8px; } "
                "QPushButton:hover { background: #00f0ff; color: #070b14; }"
            )
        else:
            self.chat_mic_btn.setStyleSheet(
                "QPushButton { background: #26161a; color: #ef4444; font-size: 15px; border: 1px solid #ef4444; border-radius: 8px; } "
                "QPushButton:hover { background: #ef4444; color: #ffffff; }"
            )

# ------------------ Initial Screen (Command HUD) ------------------
class InitialScreen(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent_window = parent
        self.use_gif_mode = False
        self.initUI()

    def initUI(self):
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)

        # Scroll area to fit perfectly on mobile screens
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("background: transparent; border: none;")

        container = QWidget()
        container.setStyleSheet("background-color: #070b14;")
        main_layout = QVBoxLayout(container)
        main_layout.setAlignment(Qt.AlignCenter)
        main_layout.setContentsMargins(20, 16, 20, 16)
        main_layout.setSpacing(14)

        # Top Sci-Fi Status Banner
        self.status_pill = QFrame()
        self.status_pill.setStyleSheet(
            "QFrame { background-color: #0d1527; border: 1px solid #00f0ff; border-radius: 16px; padding: 4px 16px; }"
        )
        pill_layout = QHBoxLayout(self.status_pill)
        pill_layout.setContentsMargins(8, 2, 8, 2)
        pill_layout.setSpacing(6)

        self.status_icon = QLabel("●")
        self.status_icon.setStyleSheet("color: #00f0ff; font-size: 12px; background: transparent;")
        pill_layout.addWidget(self.status_icon)

        self.status_label = QLabel("JARVIS ONLINE // STANDBY")
        self.status_label.setStyleSheet("color: #38bdf8; font-size: 12px; font-weight: bold; background: transparent; letter-spacing: 1px;")
        pill_layout.addWidget(self.status_label)

        main_layout.addWidget(self.status_pill, alignment=Qt.AlignCenter)

        # Center Stage: High-Tech Reactor HUD / GIF Widget
        self.center_stage = QWidget()
        center_stage_layout = QVBoxLayout(self.center_stage)
        center_stage_layout.setAlignment(Qt.AlignCenter)
        center_stage_layout.setContentsMargins(0, 0, 0, 0)

        # Scalable Vector Arc Reactor Widget (default mobile size 220, scalable)
        self.reactor = JarvisArcReactorWidget(size=230, compact=True)
        center_stage_layout.addWidget(self.reactor, alignment=Qt.AlignCenter)

        # Holographic GIF Player
        self.gif_label = QLabel()
        self.gif_label.setAlignment(Qt.AlignCenter)
        self.gif_label.setStyleSheet("border: none; background: transparent;")
        self.gif_label.setFixedSize(230, 230)
        self.gif_label.hide()

        gif_path = GraphicsDirectoryPath('Jarvis.gif')
        if os.path.exists(gif_path):
            self.movie = QMovie(gif_path)
            self.movie.setScaledSize(QSize(220, 220))
            self.gif_label.setMovie(self.movie)
        else:
            pixmap = QPixmap(GraphicsDirectoryPath('Jarvis gif.png'))
            if not pixmap.isNull():
                self.gif_label.setPixmap(pixmap.scaled(220, 220, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            self.movie = None

        center_stage_layout.addWidget(self.gif_label, alignment=Qt.AlignCenter)
        main_layout.addWidget(self.center_stage, alignment=Qt.AlignCenter)

        # Visual Mode Toggle Pill
        self.view_toggle_btn = QPushButton("⚡ Mode: Dynamic Vector HUD")
        self.view_toggle_btn.setCursor(Qt.PointingHandCursor)
        self.view_toggle_btn.setStyleSheet(
            "QPushButton { background-color: #0e1626; color: #94a3b8; font-size: 10px; "
            "border: 1px solid #1e293b; border-radius: 8px; padding: 3px 10px; } "
            "QPushButton:hover { background-color: #1e293b; color: #38bdf8; border-color: #38bdf8; }"
        )
        self.view_toggle_btn.clicked.connect(self.toggle_view_mode)
        main_layout.addWidget(self.view_toggle_btn, alignment=Qt.AlignCenter)

        # Glowing Microphone Activation Control
        mic_section = QVBoxLayout()
        mic_section.setAlignment(Qt.AlignCenter)
        mic_section.setSpacing(4)

        self.mic_btn = QPushButton()
        self.mic_btn.setFixedSize(68, 68)
        self.mic_btn.setCursor(Qt.PointingHandCursor)
        self.mic_btn.clicked.connect(self.toggle_mic)

        self.mic_glow = QGraphicsDropShadowEffect(self)
        self.mic_glow.setBlurRadius(20)
        self.mic_glow.setColor(QColor(0, 240, 255, 120))
        self.mic_glow.setOffset(0, 0)
        self.mic_btn.setGraphicsEffect(self.mic_glow)

        self.mic_caption = QLabel("MIC ACTIVE // LISTENING")
        self.mic_caption.setAlignment(Qt.AlignCenter)
        self.mic_caption.setStyleSheet("color: #00f0ff; font-size: 10px; font-weight: bold; letter-spacing: 1px;")

        self.toggled = (GetMicrophoneStatus() == "True")
        self.update_mic_ui()

        mic_section.addWidget(self.mic_btn, alignment=Qt.AlignCenter)
        mic_section.addWidget(self.mic_caption, alignment=Qt.AlignCenter)
        main_layout.addLayout(mic_section)

        # 2x2 Grid of Mobile Quick Action Cards
        grid_frame = QFrame()
        grid_frame.setStyleSheet(
            "QFrame { background-color: #0b1120; border: 1px solid #1e293b; border-radius: 12px; padding: 6px; }"
        )
        grid_layout = QGridLayout(grid_frame)
        grid_layout.setSpacing(8)

        mobile_actions = [
            ("💬 AI Chat", "open_chat", 0, 0),
            ("🔥 Live Trends", "open_trends", 0, 1),
            ("🧠 AI Trainer", "open_train", 1, 0),
            ("🇳🇵 नमस्ते जार्विस", "नमस्ते, तिमी को हौ र के के गर्न सक्छौ?", 1, 1),
        ]

        for label, action, r, c in mobile_actions:
            btn = QPushButton(label)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setStyleSheet(
                "QPushButton { background: #111a2e; color: #93c5fd; font-size: 11px; font-weight: 600; "
                "border: 1px solid #1e293b; border-radius: 8px; padding: 8px 12px; } "
                "QPushButton:hover { background: #1d4ed8; color: #ffffff; border-color: #38bdf8; }"
            )
            if action == "open_chat":
                btn.clicked.connect(self.switch_to_chat)
            elif action == "open_trends":
                btn.clicked.connect(self.switch_to_trends)
            elif action == "open_train":
                btn.clicked.connect(self.switch_to_train)
            else:
                btn.clicked.connect(lambda _, q=action: self.dispatch_quick_query(q))
            grid_layout.addWidget(btn, r, c)

        main_layout.addWidget(grid_frame)

        # Status Poller
        self.status_file_path = TempDirectoryPath('Status.data')
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_status)
        self.timer.start(100)

        scroll.setWidget(container)
        outer_layout.addWidget(scroll)

    def set_mobile_sizing(self, is_mobile: bool):
        if is_mobile:
            self.reactor.set_compact_mode(True, size=220)
        else:
            self.reactor.set_compact_mode(False, size=320)

    def toggle_view_mode(self):
        self.use_gif_mode = not self.use_gif_mode
        if self.use_gif_mode:
            self.reactor.hide()
            self.gif_label.show()
            if self.movie:
                self.movie.start()
            self.view_toggle_btn.setText("🎬 Mode: Hologram GIF")
        else:
            self.gif_label.hide()
            if self.movie:
                self.movie.stop()
            self.reactor.show()
            self.view_toggle_btn.setText("⚡ Mode: Dynamic Vector HUD")

    def dispatch_quick_query(self, query: str):
        SendUserTextQuery(query)
        self.switch_to_chat()

    def switch_to_chat(self):
        if self.parent_window and hasattr(self.parent_window, 'switch_tab'):
            self.parent_window.switch_tab(1)

    def switch_to_trends(self):
        if self.parent_window and hasattr(self.parent_window, 'switch_tab'):
            self.parent_window.switch_tab(2)

    def switch_to_train(self):
        if self.parent_window and hasattr(self.parent_window, 'switch_tab'):
            self.parent_window.switch_tab(3)

    def update_status(self):
        try:
            status_text = GetAssistantStatus()
            mic_status = (GetMicrophoneStatus() == "True")

            self.status_label.setText(status_text.upper())
            self.reactor.set_status(status_text, mic_status)

            status_lower = status_text.lower()
            if not mic_status or "muted" in status_lower:
                self.status_icon.setStyleSheet("color: #ef4444; font-size: 12px; background: transparent;")
                self.status_pill.setStyleSheet("QFrame { background-color: #201116; border: 1px solid #ef4444; border-radius: 16px; padding: 4px 16px; }")
            elif "listen" in status_lower:
                self.status_icon.setStyleSheet("color: #00f0ff; font-size: 12px; background: transparent;")
                self.status_pill.setStyleSheet("QFrame { background-color: #0c1a2e; border: 1px solid #00f0ff; border-radius: 16px; padding: 4px 16px; }")
            elif "think" in status_lower or "search" in status_lower:
                self.status_icon.setStyleSheet("color: #f59e0b; font-size: 12px; background: transparent;")
                self.status_pill.setStyleSheet("QFrame { background-color: #261b0c; border: 1px solid #f59e0b; border-radius: 16px; padding: 4px 16px; }")
            elif "answer" in status_lower or "speak" in status_lower:
                self.status_icon.setStyleSheet("color: #10b981; font-size: 12px; background: transparent;")
                self.status_pill.setStyleSheet("QFrame { background-color: #0c261b; border: 1px solid #10b981; border-radius: 16px; padding: 4px 16px; }")
            else:
                self.status_icon.setStyleSheet("color: #38bdf8; font-size: 12px; background: transparent;")
                self.status_pill.setStyleSheet("QFrame { background-color: #0d1527; border: 1px solid #1e293b; border-radius: 16px; padding: 4px 16px; }")

            is_mic_on = (GetMicrophoneStatus() == "True")
            if is_mic_on != self.toggled:
                self.toggled = is_mic_on
                self.update_mic_ui()
        except Exception:
            pass

    def update_mic_ui(self):
        icon_path = GraphicsDirectoryPath('Mic.png')
        if self.toggled:
            self.mic_btn.setIcon(QIcon(icon_path))
            self.mic_btn.setIconSize(QSize(32, 32))
            self.mic_btn.setStyleSheet(
                "QPushButton { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0f172a, stop:1 #1e3a8a); "
                "border: 2px solid #00f0ff; border-radius: 34px; } "
                "QPushButton:hover { background: #1e3a8a; border-color: #38bdf8; }"
            )
            self.mic_glow.setColor(QColor(0, 240, 255, 140))
            self.mic_caption.setText("MIC ACTIVE // LISTENING")
            self.mic_caption.setStyleSheet("color: #00f0ff; font-size: 10px; font-weight: bold; letter-spacing: 1px;")
        else:
            self.mic_btn.setIcon(QIcon(icon_path))
            self.mic_btn.setIconSize(QSize(32, 32))
            self.mic_btn.setStyleSheet(
                "QPushButton { background: #1c1114; border: 2px solid #ef4444; border-radius: 34px; } "
                "QPushButton:hover { background: #2f141a; }"
            )
            self.mic_glow.setColor(QColor(239, 68, 68, 140))
            self.mic_caption.setText("MIC MUTED // CLICK TO ACTIVATE")
            self.mic_caption.setStyleSheet("color: #ef4444; font-size: 10px; font-weight: bold; letter-spacing: 1px;")

    def toggle_mic(self):
        self.toggled = not self.toggled
        self.update_mic_ui()
        status_str = "True" if self.toggled else "False"
        SetMicrophoneStatus(status_str)
        if not self.toggled:
            SetAssistantStatus("Mic Muted (Click icon to enable)")
        else:
            SetAssistantStatus("Jarvis is Ready")

# ------------------ AI Training Lab Panel ------------------
class AITrainingLabScreen(QWidget):
    """
    Live AI Training Lab Panel with mobile-responsive scroll layout.
    Displays real-time data ingestion metrics, Knowledge Base stats,
    fine-tuning dataset progress, and live agent activity feed.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent_window = parent
        self._prev_items = 0
        self._prev_status = ""
        self._prev_source = ""
        self.initUI()
        self._setup_refresh_timer()

    def initUI(self):
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("background: transparent; border: none;")

        container = QWidget()
        container.setStyleSheet("background-color: #070b14;")
        main_layout = QVBoxLayout(container)
        main_layout.setContentsMargins(14, 12, 14, 14)
        main_layout.setSpacing(10)

        # Header
        header = QFrame()
        header.setStyleSheet(
            "QFrame { background-color: #0d1527; border: 1px solid #1e293b; "
            "border-top: 3px solid #a855f7; border-radius: 10px; padding: 8px 12px; }"
        )
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(4, 2, 4, 2)

        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        h_title = QLabel("🧠 AI TRAINING LAB")
        h_title.setStyleSheet("color: #a855f7; font-size: 13px; font-weight: bold; background: transparent; letter-spacing: 1px;")
        h_sub = QLabel("Continuous Ingestion (HN, DDG, Wiki) & Fine-Tune Builder")
        h_sub.setStyleSheet("color: #94a3b8; font-size: 10px; background: transparent;")
        title_box.addWidget(h_title)
        title_box.addWidget(h_sub)
        h_layout.addLayout(title_box)
        h_layout.addStretch()

        self.run_cycle_btn = QPushButton("⚡ Force Cycle")
        self.run_cycle_btn.setCursor(Qt.PointingHandCursor)
        self.run_cycle_btn.setStyleSheet(
            "QPushButton { background: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #7c3aed,stop:1 #a855f7); "
            "color: #fff; font-size: 11px; font-weight: bold; border-radius: 6px; padding: 6px 12px; border: none; } "
            "QPushButton:hover { background: #9333ea; }"
        )
        self.run_cycle_btn.clicked.connect(self._force_cycle)
        h_layout.addWidget(self.run_cycle_btn)
        main_layout.addWidget(header)

        # Metrics Grid (2x2 + Status)
        metrics_grid = QGridLayout()
        metrics_grid.setSpacing(8)

        self.card_kb = self._make_stat_card("🗄️ KB ITEMS", "0", "#00f0ff")
        self.card_conv = self._make_stat_card("💬 CHATS", "0", "#10b981")
        self.card_pairs = self._make_stat_card("📝 FT PAIRS", "0", "#f59e0b")
        self.card_ingested = self._make_stat_card("📥 INGESTED", "0", "#a855f7")
        self.card_status = self._make_stat_card("⚙️ STATUS", "Idle", "#38bdf8")

        metrics_grid.addWidget(self.card_kb["frame"], 0, 0)
        metrics_grid.addWidget(self.card_conv["frame"], 0, 1)
        metrics_grid.addWidget(self.card_pairs["frame"], 1, 0)
        metrics_grid.addWidget(self.card_ingested["frame"], 1, 1)
        metrics_grid.addWidget(self.card_status["frame"], 2, 0, 1, 2)
        main_layout.addLayout(metrics_grid)

        # Knowledge Categories Card
        cat_frame = QFrame()
        cat_frame.setStyleSheet(
            "QFrame { background-color: #0d1527; border: 1px solid #1e293b; border-radius: 10px; padding: 10px; }"
        )
        cat_layout = QVBoxLayout(cat_frame)
        cat_layout.setSpacing(6)
        cat_title = QLabel("📚 KNOWLEDGE CATEGORIES")
        cat_title.setStyleSheet("color: #38bdf8; font-size: 11px; font-weight: bold;")
        cat_layout.addWidget(cat_title)

        self.cat_labels = {}
        cats = [
            ("HackerNews", "#f97316"),
            ("Wikipedia", "#38bdf8"),
            ("AI & Tech", "#a855f7"),
            ("Crypto", "#eab308"),
            ("Conversations", "#10b981"),
            ("Deep Research", "#06b6d4")
        ]
        cat_grid = QGridLayout()
        for idx, (cat_name, col) in enumerate(cats):
            r, c = divmod(idx, 2)
            row_w = QWidget()
            rl = QHBoxLayout(row_w)
            rl.setContentsMargins(0, 0, 0, 0)
            dot = QLabel("●")
            dot.setStyleSheet(f"color: {col}; font-size: 10px;")
            name_lbl = QLabel(cat_name)
            name_lbl.setStyleSheet("color: #cbd5e1; font-size: 11px;")
            cnt_lbl = QLabel("0")
            cnt_lbl.setStyleSheet("color: #f1f5f9; font-weight: bold; font-size: 11px;")
            self.cat_labels[cat_name.lower().replace(" ", "_")] = cnt_lbl
            rl.addWidget(dot)
            rl.addWidget(name_lbl)
            rl.addStretch()
            rl.addWidget(cnt_lbl)
            cat_grid.addWidget(row_w, r, c)
        cat_layout.addLayout(cat_grid)
        main_layout.addWidget(cat_frame)

        # Live Activity Feed Card
        log_frame = QFrame()
        log_frame.setStyleSheet(
            "QFrame { background-color: #0d1527; border: 1px solid #1e293b; border-radius: 10px; padding: 10px; }"
        )
        log_layout = QVBoxLayout(log_frame)
        log_layout.setSpacing(6)
        log_title = QLabel("📡 LIVE PIPELINE ACTIVITY")
        log_title.setStyleSheet("color: #a855f7; font-size: 11px; font-weight: bold;")
        log_layout.addWidget(log_title)

        self.log_scroll = QScrollArea()
        self.log_scroll.setFixedHeight(140)
        self.log_scroll.setWidgetResizable(True)
        self.log_scroll.setFrameShape(QFrame.NoFrame)
        self.log_scroll.setStyleSheet("background: #060911; border-radius: 6px; padding: 4px;")

        self.log_container = QWidget()
        self.log_layout_inner = QVBoxLayout(self.log_container)
        self.log_layout_inner.setContentsMargins(4, 4, 4, 4)
        self.log_layout_inner.setSpacing(4)
        self.log_layout_inner.addStretch()
        self.log_scroll.setWidget(self.log_container)
        log_layout.addWidget(self.log_scroll)
        main_layout.addWidget(log_frame)

        scroll.setWidget(container)
        outer_layout.addWidget(scroll)

    def _make_stat_card(self, title: str, val: str, color: str) -> dict:
        frame = QFrame()
        frame.setStyleSheet(
            f"QFrame {{ background-color: #0d1527; border: 1px solid #1e293b; border-left: 3px solid {color}; border-radius: 8px; padding: 6px 10px; }}"
        )
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(4, 2, 4, 2)
        layout.setSpacing(2)

        t_lbl = QLabel(title)
        t_lbl.setStyleSheet("color: #64748b; font-size: 9px; font-weight: 600;")
        v_lbl = QLabel(val)
        v_lbl.setStyleSheet(f"color: {color}; font-size: 14px; font-weight: bold; font-family: 'Consolas', monospace;")
        layout.addWidget(t_lbl)
        layout.addWidget(v_lbl)
        return {"frame": frame, "val": v_lbl}

    def _setup_refresh_timer(self):
        self.refresh_timer = QTimer(self)
        self.refresh_timer.timeout.connect(self._refresh_metrics)
        self.refresh_timer.start(2500)
        self._refresh_metrics()

    def _add_log_entry(self, msg: str, color: str = "#94a3b8"):
        t_str = datetime.now().strftime("%H:%M:%S")
        entry = QLabel(f"[{t_str}] {msg}")
        entry.setWordWrap(True)
        entry.setStyleSheet(f"color: {color}; font-size: 10px; font-family: 'Consolas', monospace;")
        self.log_layout_inner.insertWidget(self.log_layout_inner.count() - 1, entry)
        QTimer.singleShot(50, lambda: self.log_scroll.verticalScrollBar().setValue(
            self.log_scroll.verticalScrollBar().maximum()
        ))

    def _refresh_metrics(self):
        try:
            from Backend.RealtimeTrainer import read_metrics
            m = read_metrics()
            kb_items = m.get("knowledge_items", 0)
            convs = m.get("conversations", 0)
            ft_pairs = m.get("ft_pairs", 0)
            ingested = m.get("total_ingested", 0)
            status = m.get("collector_status", "idle")
            source = m.get("active_source", "")

            self.card_kb["val"].setText(str(kb_items))
            self.card_conv["val"].setText(str(convs))
            self.card_pairs["val"].setText(str(ft_pairs))
            self.card_ingested["val"].setText(str(ingested))
            self.card_status["val"].setText(status.upper())

            cats = m.get("categories", {})
            for cat, lbl in self.cat_labels.items():
                lbl.setText(str(cats.get(cat, 0)))

            if ingested != self._prev_items and ingested > 0:
                diff = ingested - self._prev_items
                if diff > 0:
                    self._add_log_entry(f"📥 +{diff} new intelligence items stored", "#10b981")
                self._prev_items = ingested

            if status != self._prev_status:
                self._add_log_entry(f"⚙️ Status: {status.upper()}", "#38bdf8")
                self._prev_status = status
        except Exception:
            pass

    def _force_cycle(self):
        try:
            from Backend.RealtimeTrainer import data_collector
            self._add_log_entry("⚡ Manual collection cycle triggered", "#a855f7")
            threading.Thread(target=data_collector.run_collection_cycle, daemon=True).start()
        except Exception as e:
            self._add_log_entry(f"❌ Error: {e}", "#ef4444")

# ------------------ Real-Time Trends Matrix Screen ------------------
class TrendsMatrixScreen(QWidget):
    """
    Live Trends & Frontier AI Intelligence Matrix with mobile vertical scrolling.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent_window = parent
        self.initUI()

    def initUI(self):
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("background: transparent; border: none;")

        container = QWidget()
        container.setStyleSheet("background-color: #070b14;")
        main_layout = QVBoxLayout(container)
        main_layout.setContentsMargins(14, 12, 14, 14)
        main_layout.setSpacing(10)

        # Header Bar
        header_frame = QFrame()
        header_frame.setStyleSheet(
            "QFrame { background-color: #0d1527; border: 1px solid #1e293b; border-radius: 10px; padding: 8px 12px; }"
        )
        h_layout = QHBoxLayout(header_frame)
        h_layout.setContentsMargins(4, 2, 4, 2)

        title_box = QVBoxLayout()
        title_box.setSpacing(1)
        h_title = QLabel("🔥 LIVE TRENDS & INTELLIGENCE")
        h_title.setStyleSheet("color: #38bdf8; font-size: 13px; font-weight: bold; background: transparent; letter-spacing: 1px;")
        h_sub = QLabel("Multi-Agent Signals: HackerNews, AI Arxiv, Nepal Live News")
        h_sub.setStyleSheet("color: #94a3b8; font-size: 10px; background: transparent;")
        title_box.addWidget(h_title)
        title_box.addWidget(h_sub)
        h_layout.addLayout(title_box)
        h_layout.addStretch()

        self.refresh_btn = QPushButton("🔄 Scan")
        self.refresh_btn.setCursor(Qt.PointingHandCursor)
        self.refresh_btn.setStyleSheet(
            "QPushButton { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2563eb, stop:1 #06b6d4); "
            "color: #ffffff; font-size: 11px; font-weight: bold; border-radius: 6px; padding: 6px 12px; border: none; } "
            "QPushButton:hover { background: #0891b2; }"
        )
        self.refresh_btn.clicked.connect(self.scan_trends)
        h_layout.addWidget(self.refresh_btn)
        main_layout.addWidget(header_frame)

        # Category Cards (Vertical stack for mobile, expands cleanly)
        col1 = self._create_card(
            "🤖 AI & FRONTIER MODELS",
            "#00f0ff",
            [
                ("🚀 Top AI Trends Today", "What are the biggest AI trends and model breakthroughs today?"),
                ("⚡ Compare Frontier LLMs", "Compare latest frontier LLMs like GPT-OSS 120B, Qwen 27B, and DeepSeek"),
                ("🧠 Autonomous Agent Trends", "Explain state of the art autonomous AI agent architectures"),
            ]
        )
        main_layout.addWidget(col1)

        col2 = self._create_card(
            "🇳🇵 NEPAL LIVE TRENDS",
            "#10b981",
            [
                ("🇳🇵 नेपालका मुख्य ट्रेन्डिङ समाचार", "नेपालमा आज के के ट्रेन्डिङ समाचार र घटनाक्रम छन्?"),
                ("🇳🇵 काठमाडौं र प्रविधि समाचार", "नेपालको प्रविधि र सामाजिक क्षेत्रमा के नयाँ भइरहेको छ?"),
                ("🇳🇵 अर्थतन्त्र र सेयर बजार", "नेपालको अर्थतन्त्र र सेयर बजारको अवस्था कस्तो छ?"),
            ]
        )
        main_layout.addWidget(col2)

        col3 = self._create_card(
            "🌐 GLOBAL TECH & MARKETS",
            "#f59e0b",
            [
                ("🔥 Hacker News Frontpage", "Summarize top trending stories on Hacker News right now"),
                ("📈 Crypto & Market Momentum", "What are the latest cryptocurrency and market trends today?"),
                ("💻 Silicon & Hardware News", "What are the newest chip, GPU, and hardware developments?"),
            ]
        )
        main_layout.addWidget(col3)

        scroll.setWidget(container)
        outer_layout.addWidget(scroll)

    def _create_card(self, title, accent_color, prompt_items):
        frame = QFrame()
        frame.setStyleSheet(
            f"QFrame {{ background-color: #0d1527; border: 1px solid #1e293b; border-left: 3px solid {accent_color}; border-radius: 10px; padding: 10px; }}"
        )
        layout = QVBoxLayout(frame)
        layout.setSpacing(8)

        header = QLabel(title)
        header.setStyleSheet(f"color: {accent_color}; font-size: 12px; font-weight: bold; background: transparent; letter-spacing: 1px;")
        layout.addWidget(header)

        for btn_label, query in prompt_items:
            btn = QPushButton(btn_label)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setStyleSheet(
                "QPushButton { background: #111a2e; color: #f1f5f9; font-size: 11px; font-weight: 500; "
                "text-align: left; border: 1px solid #1e293b; border-radius: 6px; padding: 8px 10px; } "
                f"QPushButton:hover {{ background: #162438; color: {accent_color}; border-color: {accent_color}; }}"
            )
            btn.clicked.connect(lambda _, q=query: self.dispatch_trend_query(q))
            layout.addWidget(btn)

        return frame

    def scan_trends(self):
        self.dispatch_trend_query("What are the top AI, tech, and global trends right now?")

    def dispatch_trend_query(self, query: str):
        SendUserTextQuery(query)
        if self.parent_window and hasattr(self.parent_window, 'switch_tab'):
            self.parent_window.switch_tab(1)

# ------------------ Desktop Custom Top Bar ------------------
class CustomTopBar(QWidget):
    """
    Widescreen Top Bar used in Desktop OS mode.
    """
    def __init__(self, parent, stacked_widget):
        super().__init__(parent)
        self.parent_window = parent
        self.stacked_widget = stacked_widget
        self.drag_position = None
        self.active_tab_idx = 0
        self.initUI()

    def initUI(self):
        self.setFixedHeight(50)
        self.setStyleSheet(
            "background-color: #090e1a; border-bottom: 1px solid #1e293b;"
        )
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 0, 16, 0)
        layout.setSpacing(10)

        # Brand
        brand_layout = QHBoxLayout()
        brand_layout.setSpacing(6)
        logo_icon = QLabel("⚡")
        logo_icon.setStyleSheet("color: #00f0ff; font-size: 16px; font-weight: bold; background: transparent;")
        brand_label = QLabel(f"{Assistantname.upper()} AI // OS")
        brand_label.setStyleSheet("color: #38bdf8; font-size: 13px; font-weight: 800; background: transparent; letter-spacing: 1.5px;")
        brand_layout.addWidget(logo_icon)
        brand_layout.addWidget(brand_label)
        layout.addLayout(brand_layout)

        layout.addSpacing(12)

        # Navigation Switcher Tabs
        self.home_btn = QPushButton(" ⌂ HUD ")
        self.home_btn.setCursor(Qt.PointingHandCursor)
        self.home_btn.clicked.connect(lambda: self.switch_tab(0))
        layout.addWidget(self.home_btn)

        self.chat_btn = QPushButton(" 💬 CHAT ")
        self.chat_btn.setCursor(Qt.PointingHandCursor)
        self.chat_btn.clicked.connect(lambda: self.switch_tab(1))
        layout.addWidget(self.chat_btn)

        self.trends_btn = QPushButton(" 🔥 TRENDS ")
        self.trends_btn.setCursor(Qt.PointingHandCursor)
        self.trends_btn.clicked.connect(lambda: self.switch_tab(2))
        layout.addWidget(self.trends_btn)

        self.train_btn = QPushButton(" 🧠 AI TRAIN ")
        self.train_btn.setCursor(Qt.PointingHandCursor)
        self.train_btn.clicked.connect(lambda: self.switch_tab(3))
        layout.addWidget(self.train_btn)

        self.set_active_tab(0)

        layout.addStretch()

        # Mode Switcher (Switch to Mobile OS)
        self.mobile_mode_btn = QPushButton("📱 Phone Mode")
        self.mobile_mode_btn.setCursor(Qt.PointingHandCursor)
        self.mobile_mode_btn.setStyleSheet(
            "QPushButton { background: #1e293b; color: #38bdf8; font-size: 11px; font-weight: bold; "
            "border: 1px solid #38bdf8; border-radius: 8px; padding: 6px 12px; } "
            "QPushButton:hover { background: #38bdf8; color: #070b14; }"
        )
        self.mobile_mode_btn.clicked.connect(self.toggle_mode)
        layout.addWidget(self.mobile_mode_btn)

        # Multi-Language Picker Button
        self.lang_btn = QPushButton()
        self.lang_btn.setCursor(Qt.PointingHandCursor)
        self.update_lang_btn_text()
        self.lang_btn.clicked.connect(self.open_language_menu)
        layout.addWidget(self.lang_btn)

        # Clock
        clock_layout = QVBoxLayout()
        clock_layout.setSpacing(1)
        clock_layout.setAlignment(Qt.AlignCenter)
        self.time_lbl = QLabel()
        self.time_lbl.setStyleSheet("color: #38bdf8; font-family: 'Consolas', monospace; font-size: 12px; font-weight: bold; background: transparent;")
        self.date_lbl = QLabel()
        self.date_lbl.setStyleSheet("color: #64748b; font-size: 9px; background: transparent;")
        clock_layout.addWidget(self.time_lbl)
        clock_layout.addWidget(self.date_lbl)
        layout.addLayout(clock_layout)

        self.clock_timer = QTimer(self)
        self.clock_timer.timeout.connect(self.update_clock)
        self.clock_timer.start(1000)
        self.update_clock()

        # Window Controls
        min_btn = QPushButton("─")
        min_btn.setCursor(Qt.PointingHandCursor)
        min_btn.setStyleSheet("QPushButton { background: transparent; color: #94a3b8; font-size: 14px; font-weight: bold; border: none; padding: 6px; } QPushButton:hover { color: #f1f5f9; }")
        min_btn.clicked.connect(lambda: self.window().showMinimized())
        layout.addWidget(min_btn)

        close_btn = QPushButton("✕")
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.setStyleSheet("QPushButton { background: transparent; color: #94a3b8; font-size: 14px; font-weight: bold; border: none; padding: 6px; } QPushButton:hover { color: #ef4444; }")
        close_btn.clicked.connect(lambda: self.window().close())
        layout.addWidget(close_btn)

    def switch_tab(self, idx: int):
        self.set_active_tab(idx)
        self.stacked_widget.setCurrentIndex(idx)
        if hasattr(self.parent_window, "mobile_bottom_nav") and self.parent_window.mobile_bottom_nav:
            self.parent_window.mobile_bottom_nav.set_active_tab(idx)

    def set_active_tab(self, idx: int):
        self.active_tab_idx = idx
        active_style = (
            "QPushButton { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #1e3a8a, stop:1 #0284c7); "
            "color: #ffffff; font-size: 11px; font-weight: bold; border-radius: 8px; border: 1px solid #38bdf8; padding: 6px 14px; }"
        )
        train_active_style = (
            "QPushButton { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #6d28d9, stop:1 #9333ea); "
            "color: #ffffff; font-size: 11px; font-weight: bold; border-radius: 8px; border: 1px solid #a855f7; padding: 6px 14px; }"
        )
        idle_style = (
            "QPushButton { background-color: #0e1626; color: #94a3b8; font-size: 11px; font-weight: 500; "
            "border: 1px solid #1e293b; border-radius: 8px; padding: 6px 14px; } "
            "QPushButton:hover { background-color: #1e293b; color: #f1f5f9; }"
        )
        btns = [self.home_btn, self.chat_btn, self.trends_btn, self.train_btn]
        for i, btn in enumerate(btns):
            if i == idx:
                btn.setStyleSheet(train_active_style if idx == 3 else active_style)
            else:
                btn.setStyleSheet(idle_style)

    def open_language_menu(self):
        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu { background-color: #0b1120; border: 1px solid #1e293b; border-radius: 8px; padding: 6px; } "
            "QMenu::item { color: #f1f5f9; font-size: 12px; font-weight: 500; padding: 6px 18px; border-radius: 6px; } "
            "QMenu::item:selected { background-color: #1e3a8a; color: #00f0ff; }"
        )
        for item in SUPPORTED_LANGUAGES:
            action = QAction(item["full"], self)
            action.triggered.connect(lambda _, code=item["code"]: self.select_language(code))
            menu.addAction(action)
        menu.exec_(self.lang_btn.mapToGlobal(self.lang_btn.rect().bottomLeft()))

    def select_language(self, code: str):
        SetSelectedLanguage(code, speak_ack=True)
        self.update_lang_btn_text()
        if hasattr(self.parent_window, "mobile_header_bar") and self.parent_window.mobile_header_bar:
            self.parent_window.mobile_header_bar.update_lang_btn()

    def update_lang_btn_text(self):
        curr = GetSelectedLanguage()
        info = GetLanguageInfo(curr)
        self.lang_btn.setText(info["label"])
        self.lang_btn.setStyleSheet(
            f"QPushButton {{ background: {info['bg']}; color: {info['color']}; font-size: 11px; font-weight: bold; "
            f"border: 1px solid {info['color']}; border-radius: 8px; padding: 6px 12px; }} "
            f"QPushButton:hover {{ background: {info['color']}; color: #070b14; }}"
        )

    def toggle_mode(self):
        if hasattr(self.parent_window, "toggle_os_mode"):
            self.parent_window.toggle_os_mode()

    def update_clock(self):
        now = datetime.now()
        self.time_lbl.setText(now.strftime("%H:%M:%S"))
        self.date_lbl.setText(now.strftime("%A, %d %b"))

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self.drag_position = event.globalPos() - self.window().frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent):
        if event.buttons() == Qt.LeftButton and self.drag_position is not None:
            self.window().move(event.globalPos() - self.drag_position)
            event.accept()

# ------------------ Main Application Window ------------------
class MainWindow(QMainWindow):
    """
    Jarvis Next-Gen OS Window with dual Mobile Smartphone and Desktop Widescreen modes.
    Starts in Mobile OS mode by default as requested.
    """
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window)
        self.is_mobile = True  # Default to Mobile OS
        self.initUI()

    def initUI(self):
        # Root container
        self.central_container = QWidget()
        self.root_layout = QVBoxLayout(self.central_container)
        self.root_layout.setContentsMargins(0, 0, 0, 0)
        self.root_layout.setSpacing(0)

        # Screens Stack
        self.stacked_widget = QStackedWidget()
        self.initial_screen = InitialScreen(parent=self)
        self.chat_section = ChatSection(parent=self)
        self.trends_matrix = TrendsMatrixScreen(parent=self)
        self.training_lab = AITrainingLabScreen(parent=self)

        self.stacked_widget.addWidget(self.initial_screen)
        self.stacked_widget.addWidget(self.chat_section)
        self.stacked_widget.addWidget(self.trends_matrix)
        self.stacked_widget.addWidget(self.training_lab)

        # Mobile OS Components
        self.mobile_status_bar = MobileStatusBar(self)
        self.mobile_header_bar = MobileHeaderBar(self)
        self.mobile_bottom_nav = MobileBottomNavBar(self, self.stacked_widget)

        # Desktop Component
        self.top_bar = CustomTopBar(self, self.stacked_widget)

        # Build Layout hierarchy
        self.root_layout.addWidget(self.mobile_status_bar)
        self.root_layout.addWidget(self.mobile_header_bar)
        self.root_layout.addWidget(self.top_bar)
        self.root_layout.addWidget(self.stacked_widget, stretch=1)
        self.root_layout.addWidget(self.mobile_bottom_nav)

        self.setCentralWidget(self.central_container)

        # Apply Mobile OS mode initially
        self.apply_mode(is_mobile=True)

    def apply_mode(self, is_mobile: bool):
        self.is_mobile = is_mobile
        desktop = QApplication.desktop()
        screen_geom = desktop.availableGeometry()

        if is_mobile:
            # Smartphone dimensions (iPhone / Galaxy form factor)
            width = 418
            height = min(860, int(screen_geom.height() * 0.94))

            # Phone chassis styling with rounded corners
            self.central_container.setStyleSheet(
                "background-color: #060911; border: 3px solid #1e293b; border-radius: 38px;"
            )
            self.mobile_status_bar.show()
            self.mobile_header_bar.show()
            self.mobile_bottom_nav.show()
            self.top_bar.hide()
            self.initial_screen.set_mobile_sizing(True)
        else:
            # Widescreen Desktop dimensions
            width = min(1180, int(screen_geom.width() * 0.88))
            height = min(780, int(screen_geom.height() * 0.88))

            self.central_container.setStyleSheet(
                "background-color: #070b14; border: 1px solid #1e293b; border-radius: 14px;"
            )
            self.mobile_status_bar.hide()
            self.mobile_header_bar.hide()
            self.mobile_bottom_nav.hide()
            self.top_bar.show()
            self.initial_screen.set_mobile_sizing(False)

        self.resize(width, height)
        # Center on screen
        x = (screen_geom.width() - width) // 2
        y = (screen_geom.height() - height) // 2
        self.move(x, y)

    def toggle_os_mode(self):
        self.apply_mode(not self.is_mobile)

    def switch_tab(self, idx: int):
        self.stacked_widget.setCurrentIndex(idx)
        if hasattr(self, 'top_bar') and self.top_bar:
            self.top_bar.set_active_tab(idx)
        if hasattr(self, 'mobile_bottom_nav') and self.mobile_bottom_nav:
            self.mobile_bottom_nav.set_active_tab(idx)

def GraphicalUserInterface():
    app = QApplication.instance()
    if not app:
        app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    return window

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())