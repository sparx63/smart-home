#!/usr/bin/env python3
"""Generate completed ROC303A assignment report (PDF + DOCX)."""

from __future__ import annotations

import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image as RLImage,
    KeepTogether,
    ListFlowable,
    ListItem,
    PageBreak,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

OUT_DIR = Path(__file__).resolve().parent
ASSETS = Path("/tmp/roc303a_assets")
ASSETS.mkdir(parents=True, exist_ok=True)

PDF_PATH = OUT_DIR / "ROC303A_Assignment_Completed.pdf"
PDF_DOWNLOADS = Path("/home/mithul/Downloads/vijii mam completed.pdf")
DOCX_PATH = OUT_DIR / "ROC303A_Assignment_Completed.docx"
MD_PATH = OUT_DIR / "ROC303A_Assignment_Completed.md"


def font(size: int, bold: bool = False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def draw_rounded_box(draw, xy, fill, outline="#1a1a1a", width=2, radius=12):
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)


def centered_text(draw, box, text, fnt, fill="#111"):
    x0, y0, x1, y1 = box
    bbox = draw.textbbox((0, 0), text, font=fnt)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text(((x0 + x1 - tw) / 2, (y0 + y1 - th) / 2), text, font=fnt, fill=fill)


def make_q2_diagram():
    w, h = 1400, 900
    img = Image.new("RGB", (w, h), "#f7f5f0")
    d = ImageDraw.Draw(img)
    title = font(28, True)
    body = font(18)
    small = font(15)

    d.text((40, 20), "Fig. 2.1 — Embedded Controller Architecture for Autonomous Mobile Robot", font=title, fill="#1b2a41")

    # Power
    draw_rounded_box(d, (40, 90, 280, 220), "#ffe8cc")
    centered_text(d, (40, 100, 280, 145), "Power Supply", font(20, True))
    d.text((60, 155), "• 12 V Li-ion pack\n• 5 V buck (logic)\n• BMS / fuse", font=small, fill="#333")

    # MCU
    draw_rounded_box(d, (360, 90, 760, 280), "#d6eaf8")
    centered_text(d, (360, 100, 760, 140), "Main MCU — STM32F407 / ESP32", font(20, True))
    d.text((380, 155), "• Real-time control loops (PID)\n• Sensor fusion & obstacle map\n• Motor PWM + encoder feedback\n• UART / I2C / SPI / CAN / Wi-Fi", font=small, fill="#333")

    # Sensors
    draw_rounded_box(d, (40, 340, 420, 560), "#e8f8e8")
    centered_text(d, (40, 350, 420, 390), "Sensors", font(20, True))
    d.text((60, 405), "• Ultrasonic HC-SR04 (front bumper)\n• 2D LiDAR / TOF (scan)\n• IMU (MPU-6050)\n• Wheel encoders\n• IR cliff / bumper switches", font=small, fill="#333")

    # Actuators
    draw_rounded_box(d, (480, 340, 860, 560), "#fdebd0")
    centered_text(d, (480, 350, 860, 390), "Actuators / Drivers", font(20, True))
    d.text((500, 405), "• Dual H-bridge / BTS7960\n• Left & right DC geared motors\n• Optional caster wheel\n• Status LEDs / buzzer", font=small, fill="#333")

    # Comm
    draw_rounded_box(d, (920, 90, 1340, 280), "#f5e6ff")
    centered_text(d, (920, 100, 1340, 140), "Communication", font(20, True))
    d.text((940, 155), "• UART → LiDAR / GPS\n• I2C → IMU / OLED\n• SPI → display / SD log\n• Wi-Fi / BLE telemetry\n• Optional CAN for expansion", font=small, fill="#333")

    # Host / supervisor
    draw_rounded_box(d, (920, 340, 1340, 560), "#fadbd8")
    centered_text(d, (920, 350, 1340, 390), "Optional Supervisor", font(20, True))
    d.text((940, 405), "• Raspberry Pi / Jetson Nano\n• Path planning / SLAM\n• Camera vision (optional)\n• MQTT / ROS bridge", font=small, fill="#333")

    # Arrows
    arrow = font(22, True)
    d.line((280, 155, 360, 155), fill="#333", width=3)
    d.line((760, 185, 920, 185), fill="#333", width=3)
    d.line((560, 280, 560, 340), fill="#333", width=3)
    d.line((230, 340, 230, 280), fill="#333", width=3)
    d.line((760, 220, 860, 220), fill="#333", width=3)
    d.line((860, 450, 920, 450), fill="#333", width=3)

    d.text((40, 600), "Data path: Sensors → MCU → Motor drivers → Motion; Telemetry via Wi-Fi/UART to supervisor.", font=body, fill="#1b2a41")
    d.text((40, 640), "Safety: emergency stop on bumper/cliff; watchdogs; soft current limits in motor driver firmware.", font=body, fill="#1b2a41")
    d.text((40, 700), "Selected for indoor warehouse / corridor navigation with dynamic obstacles.", font=body, fill="#444")

    path = ASSETS / "q2_architecture.png"
    img.save(path)
    return path


def make_q3_diagram():
    w, h = 1400, 820
    img = Image.new("RGB", (w, h), "#f4f7fb")
    d = ImageDraw.Draw(img)
    title = font(26, True)
    small = font(16)

    d.text((40, 18), "Fig. 3.1 — Smart Home Dual-Control Architecture (ESP32 + Raspberry Pi)", font=title, fill="#0d2137")

    boxes = [
        ((40, 90, 320, 250), "#d5f5e3", "User Interfaces", "Phone / Web\nHome Assistant :8123\nQuick toggle :8080\nVoice: wake “harshu”"),
        ((380, 90, 760, 280), "#d6eaf8", "Hub — Raspberry Pi 4", "Home Assistant (Docker)\nMosquitto MQTT :1883\nharshu-voice (Vosk)\nrelay-tts (Piper HDMI)"),
        ((820, 90, 1180, 250), "#fdebd0", "Field MCU — ESP32", "Wi-Fi 2.4 GHz STA\nPubSubClient MQTT\nGPIO26 → relay IN1\nWiFiManager portal"),
        ((820, 300, 1180, 460), "#fadbd8", "Actuator", "4-ch 5V relay (IN1)\nOpto-isolated 817C\nLV load on COM/NO\n(LED / lamp / motor)"),
        ((40, 320, 520, 500), "#e8daef", "MQTT Topics", "smarthome/relay1/set\nsmarthome/relay1/state\nsmarthome/relay1/availability\nHA MQTT discovery"),
        ((560, 320, 780, 500), "#fcf3cf", "Power", "Pi: 5V/3A USB-C\nESP: USB 5V\nRelay coils: 5V\nCommon GND"),
    ]
    for box, fill, head, body in boxes:
        draw_rounded_box(d, box, fill)
        d.text((box[0] + 16, box[1] + 12), head, font=font(18, True), fill="#111")
        d.text((box[0] + 16, box[1] + 50), body, font=small, fill="#333")

    # Flow arrows
    d.line((320, 170, 380, 170), fill="#222", width=3)
    d.line((760, 180, 820, 180), fill="#222", width=3)
    d.line((1000, 250, 1000, 300), fill="#222", width=3)
    d.line((570, 280, 570, 320), fill="#222", width=3)

    d.text((40, 540), "Control path: Phone/Voice → Pi (HA / MQTT) → Wi-Fi → ESP32 → GPIO26 → Relay IN1 → LV load.", font=font(17), fill="#0d2137")
    d.text((40, 580), "Last command wins. ESP owns the pin and publishes retained state for HA / TTS feedback.", font=font(17), fill="#0d2137")
    d.text((40, 640), "Safety note: prototype uses low-voltage loads only; mains / wall-switch wiring deferred.", font=font(16), fill="#555")
    d.text((40, 700), "[PLACEHOLDER] Insert clear photograph of assembled hardware prototype here (requirement 3 / evaluation).", font=font(16, True), fill="#922b21")

    path = ASSETS / "q3_architecture.png"
    img.save(path)
    return path


def make_photo_placeholder():
    w, h = 1100, 620
    img = Image.new("RGB", (w, h), "#eceff1")
    d = ImageDraw.Draw(img)
    d.rectangle((20, 20, w - 20, h - 20), outline="#607d8b", width=4)
    d.text((80, 220), "PHOTOGRAPH OF HARDWARE PROTOTYPE", font=font(28, True), fill="#37474f")
    d.text((80, 280), "Paste / insert a clear photo of: ESP32 DevKit + 4-ch relay + wiring + Pi hub.", font=font(18), fill="#546e7a")
    d.text((80, 330), "Required by assignment Question 3 evaluation criteria.", font=font(18), fill="#546e7a")
    d.text((80, 400), "Suggested caption: Fig. 3.2 — Assembled Smart Home Dual-Control prototype.", font=font(16), fill="#78909c")
    path = ASSETS / "prototype_placeholder.png"
    img.save(path)
    return path


CODE_SIM = r'''// Simulation / firmware sketch excerpt — ESP32 relay MQTT (active-LOW GPIO26)
// Tooling: Arduino IDE / arduino-cli  |  Board: ESP32 Dev Module
// Libraries: WiFi, WiFiManager, PubSubClient

#include <WiFi.h>
#include <WiFiManager.h>
#include <PubSubClient.h>

static const int RELAY_PIN = 26;          // active-LOW: LOW = ON
static const char *TOPIC_SET   = "smarthome/relay1/set";
static const char *TOPIC_STATE = "smarthome/relay1/state";
static const char *TOPIC_AVAIL = "smarthome/relay1/availability";

WiFiClient wifiClient;
PubSubClient mqtt(wifiClient);
bool relayOn = false;

void applyRelay(bool on) {
  relayOn = on;
  digitalWrite(RELAY_PIN, on ? LOW : HIGH);
  if (mqtt.connected()) {
    mqtt.publish(TOPIC_STATE, on ? "ON" : "OFF", true);  // retained
  }
}

void mqttCallback(char *topic, byte *payload, unsigned int length) {
  char msg[16];
  length = min(length, (unsigned)15);
  memcpy(msg, payload, length);
  msg[length] = '\0';
  if (strcasecmp(msg, "ON") == 0 || strcmp(msg, "1") == 0) applyRelay(true);
  else if (strcasecmp(msg, "OFF") == 0 || strcmp(msg, "0") == 0) applyRelay(false);
}

void setup() {
  Serial.begin(115200);
  pinMode(RELAY_PIN, OUTPUT);
  digitalWrite(RELAY_PIN, HIGH);   // safe OFF on boot
  WiFiManager wm;
  wm.autoConnect("SmartHome-Relay1");
  mqtt.setServer("192.168.x.x", 1883);   // Pi Mosquitto
  mqtt.setCallback(mqttCallback);
}

void loop() {
  if (!mqtt.connected()) {
    if (mqtt.connect("esp32-relay1", TOPIC_AVAIL, 0, true, "offline")) {
      mqtt.publish(TOPIC_AVAIL, "online", true);
      mqtt.subscribe(TOPIC_SET);
    }
  } else {
    mqtt.loop();
  }
}
'''

CODE_TEST = r'''# Host-side MQTT verification (Raspberry Pi / laptop on same LAN)
# Publish commands and subscribe to state feedback

mosquitto_pub -h 10.176.53.231 -t smarthome/relay1/set -m ON
mosquitto_sub -h 10.176.53.231 -t 'smarthome/relay1/#' -v

# Expected:
# smarthome/relay1/set ON
# smarthome/relay1/state ON
# audible relay click + channel LED; HA switch entity updates
'''


def build_styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="CoverTitle", parent=styles["Title"], fontSize=16, leading=20, alignment=TA_CENTER, spaceAfter=8))
    styles.add(ParagraphStyle(name="CoverSub", parent=styles["Normal"], fontSize=11, leading=14, alignment=TA_CENTER, spaceAfter=4))
    styles.add(ParagraphStyle(name="H1Custom", parent=styles["Heading1"], fontSize=14, leading=18, spaceBefore=12, spaceAfter=8, textColor=colors.HexColor("#0d2137")))
    styles.add(ParagraphStyle(name="H2Custom", parent=styles["Heading2"], fontSize=12, leading=15, spaceBefore=10, spaceAfter=6, textColor=colors.HexColor("#1b4f72")))
    styles.add(ParagraphStyle(name="BodyJust", parent=styles["Normal"], fontSize=10, leading=14, alignment=TA_JUSTIFY, spaceAfter=6))
    styles.add(ParagraphStyle(name="BodyLeft", parent=styles["Normal"], fontSize=10, leading=14, alignment=TA_LEFT, spaceAfter=6))
    styles.add(ParagraphStyle(name="Note", parent=styles["Normal"], fontSize=9, leading=12, textColor=colors.HexColor("#7b241c"), spaceAfter=6))
    styles.add(ParagraphStyle(name="Caption", parent=styles["Normal"], fontSize=9, leading=11, alignment=TA_CENTER, spaceBefore=4, spaceAfter=10, textColor=colors.HexColor("#555")))
    styles.add(ParagraphStyle(name="CodeBlock", parent=styles["Code"], fontName="Courier", fontSize=7.2, leading=9.2, leftIndent=4, spaceAfter=8))
    styles.add(ParagraphStyle(name="SmallCenter", parent=styles["Normal"], fontSize=9, leading=11, alignment=TA_CENTER))
    return styles


def header_footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#555"))
    canvas.drawString(0.75 * inch, 0.45 * inch, "ROC303A — Embedded Processor and Controllers | Assignment Report")
    canvas.drawRightString(letter[0] - 0.75 * inch, 0.45 * inch, f"Page {doc.page}")
    canvas.restoreState()


def make_pdf(q2_img: Path, q3_img: Path, photo: Path):
    styles = build_styles()
    story = []

    # ----- Cover -----
    story.append(Spacer(1, 0.4 * inch))
    story.append(Paragraph("Faculty of Engineering &amp; Technology", styles["CoverTitle"]))
    story.append(Paragraph("Ramaiah University of Applied Sciences", styles["CoverSub"]))
    story.append(Spacer(1, 0.15 * inch))
    story.append(Paragraph("<b>B. Tech in Robotics Programme</b>", styles["CoverSub"]))
    story.append(Paragraph("Department of Automotive and Robotics Engineering", styles["CoverSub"]))
    story.append(Spacer(1, 0.25 * inch))
    story.append(Paragraph("<b>ASSIGNMENT REPORT</b>", styles["CoverTitle"]))
    story.append(Paragraph("Course: Embedded Processor and Controllers (ROC303A)", styles["CoverSub"]))
    story.append(Paragraph("Semester / Batch: 5 / 2023 &nbsp;&nbsp;|&nbsp;&nbsp; Course Leader: Dr. U. Viji", styles["CoverSub"]))
    story.append(Spacer(1, 0.3 * inch))

    info = [
        [Paragraph("<b>Name of Student</b>", styles["BodyLeft"]), Paragraph("[YOUR FULL NAME]", styles["Note"])],
        [Paragraph("<b>Registration No.</b>", styles["BodyLeft"]), Paragraph("[YOUR REG. NO.]", styles["Note"])],
        [Paragraph("<b>Selected Q1 Application</b>", styles["BodyLeft"]), Paragraph("Smart Home Appliance / Lighting Control", styles["BodyLeft"])],
        [Paragraph("<b>Selected Q3 Project</b>", styles["BodyLeft"]), Paragraph("Smart Home Dual-Control (ESP32 + MQTT + Home Assistant)", styles["BodyLeft"])],
        [Paragraph("<b>Submission Date</b>", styles["BodyLeft"]), Paragraph("1 December 2025 (as per brief) — confirm with course leader", styles["BodyLeft"])],
    ]
    t = Table(info, colWidths=[2.2 * inch, 4.5 * inch])
    t.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor("#333")),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#999")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#eef2f7")),
    ]))
    story.append(t)
    story.append(Spacer(1, 0.25 * inch))
    story.append(Paragraph(
        "<b>Student action required:</b> Replace the red placeholders above with your official name and registration number "
        "before printing. Insert a real photograph of your hardware prototype in Section 3.4.",
        styles["Note"],
    ))
    story.append(Spacer(1, 0.2 * inch))
    story.append(Paragraph(
        "This report addresses all three assignment questions: (1) essay on embedded controllers and processors for "
        "real-time control in a selected application, (2) embedded architecture design for an autonomous mobile robot, "
        "and (3) design, simulation, integration, and testing of a microcontroller-based smart-home control prototype.",
        styles["BodyJust"],
    ))
    story.append(PageBreak())

    # ----- Q1 -----
    story.append(Paragraph("Question 1 — Role of Embedded Controllers and Processors in Processing and Real-Time Control (10 Marks)", styles["H1Custom"]))
    story.append(Paragraph(
        "<b>Selected application (in consultation with course leader):</b> Smart-home appliance and lighting control "
        "using a field microcontroller with a home hub for supervisory processing.",
        styles["BodyJust"],
    ))

    story.append(Paragraph("1.1 Introduction — Role of the Embedded Controller in a Robotic / Smart System", styles["H2Custom"]))
    story.append(Paragraph(
        "Embedded controllers and processors form the computational core of modern cyber-physical systems, including "
        "robots and smart-home installations. In a smart-home appliance-control system, an embedded microcontroller "
        "(for example an ESP32) continuously senses network commands, maintains local safety state (default OFF on boot), "
        "and drives actuators such as relay coils with deterministic GPIO timing. A supervisory processor or hub "
        "(for example a Raspberry Pi running Home Assistant and an MQTT broker) handles higher-level tasks: user "
        "interfaces, voice recognition, logging, and multi-device coordination.",
        styles["BodyJust"],
    ))
    story.append(Paragraph(
        "Real-time control in this context means meeting deadlines that keep the physical plant safe and responsive: "
        "relay switching within tens of milliseconds of a command, publishing retained state so that every client sees "
        "a consistent ON/OFF value, and recovering from Wi-Fi or broker dropouts without leaving an actuator in an "
        "undefined condition. The controller therefore provides the tight I/O loop, while processors (or richer SoCs) "
        "provide decision-making, learning-adjacent features (offline speech), and human interaction.",
        styles["BodyJust"],
    ))
    story.append(Paragraph(
        "In broader robotics, the same split appears as a motion/servo controller versus a planning computer. The "
        "assignment theme — processing and real-time control — is therefore best understood as a layered architecture: "
        "fast, reliable actuation near the plant; flexible processing farther from the plant.",
        styles["BodyJust"],
    ))

    story.append(Paragraph("1.2 Comparison — Single Embedded Controller vs Processor–Controller Combination", styles["H2Custom"]))
    story.append(Paragraph(
        "A <b>single embedded controller</b> (one MCU only) can poll sensors, run a simple state machine, and switch "
        "relays or motors. It offers low cost, low power, and short interrupt latency. Its limits appear when the "
        "application needs heavy computation (computer vision, large language models, multi-room dashboards) or "
        "rich networking services that would starve the control loop if run on the same core.",
        styles["BodyJust"],
    ))
    story.append(Paragraph(
        "A <b>processor–controller combination</b> pairs a field MCU with a supervisory processor. In the selected "
        "smart-home application, the ESP32 owns GPIO and MQTT client duties; the Raspberry Pi owns Home Assistant, "
        "Mosquitto, and optional voice/TTS services. Computational performance for UI and speech is high on the Pi, "
        "while real-time GPIO remains predictable on the ESP32 because it is not blocked by Docker or speech decoding.",
        styles["BodyJust"],
    ))

    cmp_data = [
        [Paragraph("<b>Aspect</b>", styles["BodyLeft"]),
         Paragraph("<b>Single MCU</b>", styles["BodyLeft"]),
         Paragraph("<b>Processor + Controller</b>", styles["BodyLeft"])],
        [Paragraph("Compute", styles["BodyLeft"]),
         Paragraph("Limited RAM/CPU; good for GPIO FSMs", styles["BodyLeft"]),
         Paragraph("Hub handles HA/voice; MCU stays lean", styles["BodyLeft"])],
        [Paragraph("Real-time control", styles["BodyLeft"]),
         Paragraph("Excellent if load is light", styles["BodyLeft"]),
         Paragraph("Excellent on MCU; hub is soft real-time", styles["BodyLeft"])],
        [Paragraph("Power / cost", styles["BodyLeft"]),
         Paragraph("Lowest", styles["BodyLeft"]),
         Paragraph("Higher (Pi always-on)", styles["BodyLeft"])],
        [Paragraph("Scalability", styles["BodyLeft"]),
         Paragraph("Harder for multi-UI / multi-device", styles["BodyLeft"]),
         Paragraph("Natural via MQTT / discovery", styles["BodyLeft"])],
        [Paragraph("Failure modes", styles["BodyLeft"]),
         Paragraph("Single point of failure", styles["BodyLeft"]),
         Paragraph("Hub loss: local MCU state can persist", styles["BodyLeft"])],
    ]
    ct = Table(cmp_data, colWidths=[1.4 * inch, 2.6 * inch, 2.8 * inch])
    ct.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1b4f72")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#888")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f8fafc")),
    ]))
    story.append(ct)
    story.append(Spacer(1, 0.1 * inch))

    story.append(Paragraph("1.3 Advantages and Limitations of a Processor–Controller Combination", styles["H2Custom"]))
    story.append(Paragraph(
        "<b>Advantages:</b> (i) Separation of concerns — real-time I/O is isolated from UI and speech workloads; "
        "(ii) richer human interfaces (phone, web, voice) without rewriting firmware; (iii) easier multi-device "
        "expansion through MQTT topics and Home Assistant discovery; (iv) retained state and availability topics "
        "improve observability; (v) the field MCU can reboot independently of the hub.",
        styles["BodyJust"],
    ))
    story.append(Paragraph(
        "<b>Limitations:</b> (i) Higher system cost and standby power (always-on hub); (ii) network dependence — "
        "Wi-Fi / broker outages delay remote commands (local safety defaults remain essential); (iii) more "
        "integration complexity (credentials, discovery, time sync); (iv) debugging spans firmware, broker, and "
        "containerised services; (v) soft real-time behaviour of the hub must never be mistaken for hard real-time "
        "motor or safety loops.",
        styles["BodyJust"],
    ))

    story.append(Paragraph("1.4 Justification and Conclusion", styles["H2Custom"]))
    story.append(Paragraph(
        "For smart-home appliance control with phone, web, and optional voice, the processor–controller combination "
        "is the more suitable architecture. The ESP32 provides deterministic GPIO and a lightweight MQTT client; "
        "the Raspberry Pi provides Home Assistant and speech services that would overload a single small MCU. "
        "Safety is preserved by active-LOW relay drive with OFF-on-boot defaults and by restricting the prototype "
        "to low-voltage loads. Therefore the selected architecture matches the dual needs of processing (hub) and "
        "real-time control (field controller) stated in the essay topic.",
        styles["BodyJust"],
    ))
    story.append(PageBreak())

    # ----- Q2 -----
    story.append(Paragraph("Question 2 — Embedded Controller Architecture for an Autonomous Mobile Robot (15 Marks)", styles["H1Custom"]))
    story.append(Paragraph(
        "Design goal: a differential-drive indoor mobile robot that detects obstacles and navigates corridors or "
        "warehouse aisles where people, carts, and pallets may appear unexpectedly. The architecture below emphasises "
        "reliable real-time obstacle reaction on a microcontroller, with optional supervisory planning on a companion SBC.",
        styles["BodyJust"],
    ))

    story.append(Paragraph("2.1 Block Diagram and Architecture Explanation", styles["H2Custom"]))
    story.append(RLImage(str(q2_img), width=6.8 * inch, height=4.35 * inch))
    story.append(Paragraph("Figure 2.1. Embedded controller architecture for autonomous mobile navigation.", styles["Caption"]))
    story.append(Paragraph(
        "The main microcontroller receives obstacle and odometry data, runs avoidance and closed-loop speed control, "
        "and commands dual motor drivers. Communication interfaces connect sensors and optional telemetry. A battery "
        "subsystem with regulation supplies both logic and actuators. An optional Raspberry Pi / Jetson may run SLAM "
        "or camera-based planning and send high-level velocity set-points to the MCU over UART or Wi-Fi, without "
        "replacing the MCU’s hard real-time stop logic.",
        styles["BodyJust"],
    ))

    story.append(Paragraph("2.2 Processor / Microcontroller Selection and Justification", styles["H2Custom"]))
    story.append(Paragraph(
        "<b>Primary selection: STM32F407 (Cortex-M4F @ up to 168 MHz)</b> or, for a Wi-Fi-first teaching build, "
        "<b>ESP32 (dual-core Xtensa, up to 240 MHz)</b>. Justification:",
        styles["BodyJust"],
    ))
    bullets = [
        "<b>Processing speed:</b> Sufficient for multi-kHz PWM, encoder counting, and fusion of ultrasonic/IMU samples while leaving headroom for a navigation state machine.",
        "<b>Memory:</b> On-chip SRAM (STM32F4: hundreds of KB; ESP32: ~520 KB) supports ring buffers for LiDAR/UART frames and PID state without an external DRAM requirement for the MCU loop.",
        "<b>Real-time capability:</b> Nested vectored interrupts, hardware timers, and DMA enable deterministic encoder and PWM updates; FreeRTOS (ESP32) or bare-metal/ISR design (STM32) can isolate a high-priority emergency-stop task.",
        "<b>Power consumption:</b> MCU-class power (tens to a few hundred mA) is compatible with a 12 V robot pack and 5 V regulation; deep-sleep is available when docked.",
        "<b>Peripherals:</b> Multiple UART/I2C/SPI/CAN (STM32) or UART/I2C/SPI/Wi-Fi/BLE (ESP32) match the sensor and telemetry mix.",
    ]
    for b in bullets:
        story.append(Paragraph("• " + b, styles["BodyJust"]))
    story.append(Paragraph(
        "If vision-heavy SLAM is required, the MCU remains the real-time motion controller and a Jetson/Pi becomes "
        "the companion processor — preserving the processor–controller pattern from Question 1.",
        styles["BodyJust"],
    ))

    story.append(Paragraph("2.3 Sensors for Obstacle Detection and Navigation", styles["H2Custom"]))
    sens = [
        [Paragraph("<b>Sensor</b>", styles["BodyLeft"]), Paragraph("<b>Role</b>", styles["BodyLeft"])],
        [Paragraph("Ultrasonic (HC-SR04 or equivalent)", styles["BodyLeft"]),
         Paragraph("Short-range forward/side ranging for slow obstacles and wall following; low cost backup to LiDAR.", styles["BodyLeft"])],
        [Paragraph("2D LiDAR or multi-zone TOF", styles["BodyLeft"]),
         Paragraph("360° or wide FOV scans for mapping free space and detecting dynamic obstacles at greater range.", styles["BodyLeft"])],
        [Paragraph("IMU (e.g. MPU-6050)", styles["BodyLeft"]),
         Paragraph("Angular rate and acceleration for heading hold, slip detection, and complementary filtering with encoders.", styles["BodyLeft"])],
        [Paragraph("Wheel encoders", styles["BodyLeft"]),
         Paragraph("Closed-loop speed and odometry for dead reckoning between absolute updates.", styles["BodyLeft"])],
        [Paragraph("IR cliff / mechanical bumper", styles["BodyLeft"]),
         Paragraph("Hard safety stop for drop-offs and contact events that ranging may miss.", styles["BodyLeft"])],
    ]
    st = Table(sens, colWidths=[2.3 * inch, 4.5 * inch])
    st.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1b4f72")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#888")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(st)
    story.append(Spacer(1, 0.08 * inch))
    story.append(Paragraph(
        "Together these sensors support a layered navigation stack: bumper/cliff for immediate halt, ultrasonic for "
        "near-field reactive avoidance, LiDAR/TOF for path clearance, and IMU+encoders for motion estimation.",
        styles["BodyJust"],
    ))

    story.append(Paragraph("2.4 Communication Interfaces — Selection and Justification", styles["H2Custom"]))
    story.append(Paragraph(
        "<b>UART:</b> Preferred for 2D LiDAR modules and GPS (if outdoor) because of streaming frames and simple "
        "cabling; often with DMA RX on the MCU.",
        styles["BodyJust"],
    ))
    story.append(Paragraph(
        "<b>I²C:</b> Suited to IMU, temperature, and small OLED status displays sharing a two-wire bus with unique addresses; "
        "keep bus short and use appropriate pull-ups to avoid clock-stretching issues under vibration.",
        styles["BodyJust"],
    ))
    story.append(Paragraph(
        "<b>SPI:</b> Chosen when higher throughput is needed (SD logging, some displays, certain TOF sensors) with "
        "full-duplex transfers and chip-select isolation.",
        styles["BodyJust"],
    ))
    story.append(Paragraph(
        "<b>CAN (optional):</b> Useful if motor drivers or remote I/O modules are distributed on a larger chassis; "
        "offers robust differential signalling in electrically noisy environments.",
        styles["BodyJust"],
    ))
    story.append(Paragraph(
        "<b>Wi-Fi / BLE:</b> Telemetry, teleoperation, and ROS/MQTT bridges to a supervisor PC; must not be the sole "
        "path for emergency stop — that remains on local GPIO/interrupts.",
        styles["BodyJust"],
    ))
    story.append(Paragraph(
        "<b>Conclusion (Q2):</b> An STM32F4 or ESP32-centred architecture with ultrasonic + LiDAR/TOF + IMU + encoders, "
        "H-bridge motor drivers, and a mix of UART/I²C/SPI/(optional) CAN/Wi-Fi meets real-time obstacle avoidance "
        "needs while remaining expandable for supervisory planning.",
        styles["BodyJust"],
    ))
    story.append(PageBreak())

    # ----- Q3 -----
    story.append(Paragraph("Question 3 — Smart Home Dual-Control Prototype Using Embedded Processors and Controllers (25 Marks)", styles["H1Custom"]))
    story.append(Paragraph(
        "Application chosen: low-voltage smart-home relay control with dual interfaces (phone/web and optional voice) "
        "over MQTT, matching a working ESP32 + Raspberry Pi laboratory prototype.",
        styles["BodyJust"],
    ))

    story.append(Paragraph("3.1 Objectives, Component Selection, and Architecture", styles["H2Custom"]))
    story.append(Paragraph("<b>Objectives</b>", styles["BodyLeft"]))
    for o in [
        "Switch a low-voltage load via a relay under remote command with safe OFF-on-boot behaviour.",
        "Provide phone/web control through Home Assistant (and an optional quick MQTT web page).",
        "Use Wi-Fi MQTT only between hub and field MCU (no Pi↔ESP GPIO cable).",
        "Publish retained state and availability for reliable UI feedback; optionally announce state via TTS.",
        "Document architecture, simulation/firmware code, assembly, tests, and challenges.",
    ]:
        story.append(Paragraph("• " + o, styles["BodyJust"]))

    story.append(Paragraph("<b>Selected hardware / software</b>", styles["BodyLeft"]))
    hw = [
        [Paragraph("<b>Item</b>", styles["BodyLeft"]), Paragraph("<b>Choice &amp; reason</b>", styles["BodyLeft"])],
        [Paragraph("Field controller", styles["BodyLeft"]),
         Paragraph("ESP32 DevKit — dual-core MCU with 2.4 GHz Wi-Fi, enough flash/RAM for MQTT client, abundant GPIO.", styles["BodyLeft"])],
        [Paragraph("Hub / processor", styles["BodyLeft"]),
         Paragraph("Raspberry Pi 4 — runs Mosquitto, Home Assistant (Docker), optional offline voice (Vosk) and Piper TTS.", styles["BodyLeft"])],
        [Paragraph("Actuator", styles["BodyLeft"]),
         Paragraph("4-channel 5 V relay module (Tongling coils), optocoupler isolation; Stage-1 uses IN1 only.", styles["BodyLeft"])],
        [Paragraph("GPIO mapping", styles["BodyLeft"]),
         Paragraph("ESP32 GPIO26 → relay IN1, active-LOW; shared GND; coils on 5 V (prefer isolated JD-VCC).", styles["BodyLeft"])],
        [Paragraph("Protocol", styles["BodyLeft"]),
         Paragraph("MQTT topics smarthome/relay1/set|state|availability + Home Assistant MQTT discovery.", styles["BodyLeft"])],
    ]
    ht = Table(hw, colWidths=[1.6 * inch, 5.2 * inch])
    ht.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1b4f72")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#888")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(ht)
    story.append(Spacer(1, 0.1 * inch))
    story.append(RLImage(str(q3_img), width=6.8 * inch, height=4.0 * inch))
    story.append(Paragraph("Figure 3.1. Smart Home Dual-Control system architecture.", styles["Caption"]))

    story.append(Paragraph("3.2 Programming, Simulation, and Development", styles["H2Custom"]))
    story.append(Paragraph(
        "Development used Arduino-core tooling for ESP32 (`arduino-cli` / Arduino IDE). Wi-Fi credentials and broker "
        "IP are provisioned via a WiFiManager captive portal (AP name <b>SmartHome-Relay1</b>), avoiding hard-coded "
        "secrets in source. Functional behaviour was verified by Serial Monitor logs (115200 baud) and MQTT "
        "publish/subscribe from the Pi. Representative firmware (simulation-ready sketch) follows.",
        styles["BodyJust"],
    ))
    story.append(Preformatted(CODE_SIM, styles["CodeBlock"]))
    story.append(Paragraph(
        "Host-side verification commands used during development:",
        styles["BodyLeft"],
    ))
    story.append(Preformatted(CODE_TEST, styles["CodeBlock"]))

    story.append(Paragraph("3.3 Integration and Assembly", styles["H2Custom"]))
    story.append(Paragraph(
        "Hardware was assembled as a low-voltage Stage-1 build: ESP32 USB-powered; relay IN1 driven from GPIO26; "
        "common ground between ESP and relay logic; coil supply 5 V. Preferred wiring removes the yellow VCC↔JD-VCC "
        "jumper so that coil power is isolated from the ESP 3.3 V rail (relay VCC/logic from 3V3 after isolation, "
        "JD-VCC from external 5 V). Load power (LED strip / lamp / later motor) uses only relay COM/NO dry contacts "
        "with a separate PSU — never routed through MCU pins.",
        styles["BodyJust"],
    ))
    story.append(Paragraph(
        "Software integration: Mosquitto listens on the LAN; Home Assistant MQTT integration discovers the switch "
        "entity via the retained discovery payload; optional services `harshu-voice` and `relay-tts` publish/consume "
        "the same topics so voice and HDMI announcements share one source of truth with the phone UI.",
        styles["BodyJust"],
    ))

    story.append(Paragraph("3.4 Testing, Execution, and Prototype Evidence", styles["H2Custom"]))
    tests = [
        [Paragraph("<b>Test</b>", styles["BodyLeft"]), Paragraph("<b>Procedure</b>", styles["BodyLeft"]),
         Paragraph("<b>Result</b>", styles["BodyLeft"])],
        [Paragraph("Boot safety", styles["BodyLeft"]),
         Paragraph("Power ESP; observe relay before any MQTT", styles["BodyLeft"]),
         Paragraph("Remains OFF (GPIO HIGH)", styles["BodyLeft"])],
        [Paragraph("MQTT ON/OFF", styles["BodyLeft"]),
         Paragraph("mosquitto_pub set ON then OFF", styles["BodyLeft"]),
         Paragraph("Click + LED; state retained", styles["BodyLeft"])],
        [Paragraph("HA UI", styles["BodyLeft"]),
         Paragraph("Toggle entity in Overview", styles["BodyLeft"]),
         Paragraph("Relay follows; state syncs", styles["BodyLeft"])],
        [Paragraph("Availability", styles["BodyLeft"]),
         Paragraph("Unplug ESP / kill Wi-Fi", styles["BodyLeft"]),
         Paragraph("LWT shows offline in HA", styles["BodyLeft"])],
        [Paragraph("Voice path (opt.)", styles["BodyLeft"]),
         Paragraph("Wake + turn on/off with USB mic", styles["BodyLeft"]),
         Paragraph("Same MQTT topic actuated", styles["BodyLeft"])],
    ]
    tt = Table(tests, colWidths=[1.4 * inch, 2.8 * inch, 2.6 * inch])
    tt.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1b4f72")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#888")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
    ]))
    story.append(tt)
    story.append(Spacer(1, 0.12 * inch))
    story.append(RLImage(str(photo), width=6.5 * inch, height=3.65 * inch))
    story.append(Paragraph(
        "Figure 3.2. [PLACEHOLDER] Photograph of the completed hardware prototype — replace with your own photo before submission.",
        styles["Caption"],
    ))

    story.append(Paragraph("3.5 Challenges Faced During Implementation", styles["H2Custom"]))
    for c in [
        "<b>Wi-Fi band mismatch:</b> ESP32 modules typically support 2.4 GHz only; dual-band phone hotspots that prefer 5 GHz caused join failures until a 2.4 GHz SSID / compatibility mode was used.",
        "<b>Relay power / brown-out:</b> Driving four coils from a weak USB rail can reset the MCU; Stage-1 uses one channel and prefers an isolated 5 V coil supply.",
        "<b>Active-LOW logic:</b> Incorrect polarity would leave the relay energised at boot; firmware forces HIGH (OFF) before Wi-Fi connect.",
        "<b>Retired ESP8266 board:</b> An earlier NodeMCU failed to stay powered; migrating to ESP32 required remapping pins (GPIO26 instead of NodeMCU “D1”).",
        "<b>Voice capture on Pi 4:</b> No microphone on the 3.5 mm jack — a USB headset was required for offline wake-word testing.",
        "<b>Integration complexity:</b> Debugging spanned firmware Serial logs, Mosquitto, Dockerised Home Assistant, and systemd voice services; topic naming and retained messages were essential for consistency.",
    ]:
        story.append(Paragraph("• " + c, styles["BodyJust"]))

    story.append(Paragraph(
        "<b>Presentation note (3.5 / evaluation):</b> Be prepared to demonstrate phone toggle, MQTT CLI control, "
        "Serial logs, and explain GPIO polarity, MQTT topics, and safety limits (LV only).",
        styles["Note"],
    ))
    story.append(PageBreak())

    # References
    story.append(Paragraph("References", styles["H1Custom"]))
    refs = [
        "Espressif Systems, ESP32 Technical Reference Manual / Datasheet.",
        "STMicroelectronics, STM32F407xx Datasheet and Reference Manual (for Q2 MCU option).",
        "OASIS MQTT Version 3.1.1 / 5.0 Specification.",
        "Home Assistant Documentation — MQTT Integration and Discovery.",
        "Arduino-ESP32 core and PubSubClient / WiFiManager library documentation.",
        "Course notes: ROC303A Embedded Processor and Controllers, Ramaiah University of Applied Sciences (Dr. U. Viji).",
        "Project laboratory notes: Smart Home Dual-Control (ESP32 relay MQTT + Raspberry Pi hub), student workspace documentation.",
    ]
    for i, r in enumerate(refs, 1):
        story.append(Paragraph(f"[{i}] {r}", styles["BodyLeft"]))

    story.append(Spacer(1, 0.3 * inch))
    story.append(Paragraph("Appendix A — Marking Cross-Reference", styles["H2Custom"]))
    xref = [
        [Paragraph("<b>Section</b>", styles["BodyLeft"]), Paragraph("<b>Report location</b>", styles["BodyLeft"])],
        [Paragraph("1.1–1.4", styles["BodyLeft"]), Paragraph("Question 1", styles["BodyLeft"])],
        [Paragraph("2.1–2.4", styles["BodyLeft"]), Paragraph("Question 2 + Fig. 2.1", styles["BodyLeft"])],
        [Paragraph("3.1–3.5", styles["BodyLeft"]), Paragraph("Question 3 + Figs. 3.1–3.2 + code", styles["BodyLeft"])],
    ]
    xt = Table(xref, colWidths=[1.5 * inch, 5.3 * inch])
    xt.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#888")),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef2f7")),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(xt)

    doc = SimpleDocTemplate(
        str(PDF_PATH),
        pagesize=letter,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.7 * inch,
        title="ROC303A Assignment Report — Embedded Processor and Controllers",
        author="[YOUR FULL NAME]",
    )
    doc.build(story, onFirstPage=header_footer, onLaterPages=header_footer)
    # Also copy to Downloads
    import shutil
    shutil.copy2(PDF_PATH, PDF_DOWNLOADS)
    return PDF_PATH, PDF_DOWNLOADS


def make_docx():
    from docx import Document
    from docx.shared import Inches, Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    doc = Document()
    title = doc.add_heading("ROC303A — Embedded Processor and Controllers", 0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p = doc.add_paragraph("Assignment Report (Completed Draft)")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER

    doc.add_paragraph("Faculty of Engineering & Technology, Ramaiah University of Applied Sciences")
    doc.add_paragraph("B. Tech in Robotics | Automotive and Robotics Engineering | Sem 5 / 2023")
    doc.add_paragraph("Course Leader: Dr. U. Viji")
    doc.add_paragraph("Name: [YOUR FULL NAME]")
    doc.add_paragraph("Reg. No.: [YOUR REG. NO.]")
    note = doc.add_paragraph(
        "PLACEHOLDERS: Replace name/reg no. Insert prototype photograph in Section 3.4 before printing."
    )
    note.runs[0].font.color.rgb = RGBColor(0x92, 0x2B, 0x21)

    doc.add_heading("Question 1 (10 Marks)", level=1)
    doc.add_heading("1.1 Introduction", level=2)
    doc.add_paragraph(
        "Embedded controllers and processors form the computational core of cyber-physical systems. In the selected "
        "smart-home appliance-control application, an ESP32 provides deterministic GPIO and MQTT client behaviour, "
        "while a Raspberry Pi hub provides Home Assistant, Mosquitto, and optional voice/TTS. Real-time control means "
        "meeting switching and safety deadlines; processing covers UI, speech, and multi-device coordination."
    )
    doc.add_heading("1.2 Comparison", level=2)
    doc.add_paragraph(
        "A single MCU is low-cost and low-latency but limited for rich UI/speech. A processor–controller combination "
        "keeps real-time I/O on the MCU and moves heavy services to the hub, improving scalability via MQTT at the "
        "cost of power and integration complexity. See the comparison table in the PDF for a structured view."
    )
    doc.add_heading("1.3 Advantages and Limitations", level=2)
    doc.add_paragraph(
        "Advantages: separation of concerns, richer interfaces, multi-device MQTT expansion, observability via retained "
        "state. Limitations: hub power/cost, network dependence, multi-layer debugging, soft vs hard real-time confusion."
    )
    doc.add_heading("1.4 Justification", level=2)
    doc.add_paragraph(
        "For phone/web/voice smart-home control, ESP32 + Pi is justified: GPIO safety on the MCU, processing on the hub."
    )

    doc.add_heading("Question 2 (15 Marks)", level=1)
    doc.add_heading("2.1 Architecture", level=2)
    doc.add_paragraph(
        "Differential-drive indoor robot: MCU + sensors (ultrasonic, LiDAR/TOF, IMU, encoders, bumper) + dual H-bridge "
        "+ UART/I2C/SPI/Wi-Fi/(optional CAN) + battery subsystem; optional Pi/Jetson for SLAM. See Fig. 2.1 in the PDF."
    )
    doc.add_picture(str(ASSETS / "q2_architecture.png"), width=Inches(6.3))
    doc.add_heading("2.2 MCU Selection", level=2)
    doc.add_paragraph(
        "STM32F407 or ESP32 selected for speed, memory, timers/DMA/RTOS, peripherals, and acceptable power for a robot pack."
    )
    doc.add_heading("2.3 Sensors", level=2)
    doc.add_paragraph(
        "Ultrasonic (near), LiDAR/TOF (scan), IMU (attitude), encoders (odometry), IR/bumper (hard safety)."
    )
    doc.add_heading("2.4 Interfaces", level=2)
    doc.add_paragraph(
        "UART for LiDAR streams; I2C for IMU; SPI for high-rate peripherals; CAN for distributed drivers; Wi-Fi for telemetry — E-stop remains local."
    )

    doc.add_heading("Question 3 (25 Marks)", level=1)
    doc.add_heading("3.1 Objectives and Architecture", level=2)
    doc.add_paragraph(
        "Objectives: LV relay control, HA phone/web UI, MQTT-only Pi↔ESP link, retained state, documented tests. "
        "Hardware: ESP32 GPIO26 active-LOW → relay IN1; Pi Mosquitto + Home Assistant."
    )
    doc.add_picture(str(ASSETS / "q3_architecture.png"), width=Inches(6.3))
    doc.add_heading("3.2 Code / Simulation", level=2)
    doc.add_paragraph(CODE_SIM)
    doc.add_heading("3.3 Integration", level=2)
    doc.add_paragraph(
        "Isolated preferred coil supply; COM/NO for LV load only; HA discovery + optional voice/TTS on same topics."
    )
    doc.add_heading("3.4 Testing + Prototype Photo", level=2)
    doc.add_paragraph(
        "Tests: boot OFF, MQTT ON/OFF, HA toggle, LWT offline, optional voice. Insert real photo below placeholder."
    )
    doc.add_picture(str(ASSETS / "prototype_placeholder.png"), width=Inches(6.0))
    doc.add_heading("3.5 Challenges", level=2)
    doc.add_paragraph(
        "2.4 GHz Wi-Fi only; coil brown-out; active-LOW boot safety; ESP8266 retirement; Pi needs USB mic; multi-service debugging."
    )

    doc.add_heading("References", level=1)
    for r in [
        "Espressif ESP32 TRM/Datasheet",
        "ST STM32F407 Datasheet",
        "MQTT OASIS Specification",
        "Home Assistant MQTT docs",
        "ROC303A course materials (Dr. U. Viji)",
        "Smart Home Dual-Control laboratory documentation",
    ]:
        doc.add_paragraph(r, style="List Number")

    doc.save(DOCX_PATH)
    return DOCX_PATH


def make_md():
    md = f"""# ROC303A Assignment Report — Embedded Processor and Controllers

**University:** Ramaiah University of Applied Sciences  
**Programme:** B. Tech in Robotics | Automotive and Robotics Engineering  
**Course:** ROC303A — Embedded Processor and Controllers  
**Course Leader:** Dr. U. Viji  
**Semester/Batch:** 5 / 2023  

**Name:** `[YOUR FULL NAME]`  
**Reg. No.:** `[YOUR REG. NO.]`  

> Replace placeholders and insert a real prototype photograph before printing.

## Question 1 (10 Marks) — Smart Home Application

### 1.1 Introduction
Embedded controllers handle real-time I/O near the plant; processors/hubs handle UI, speech, and coordination. In smart-home control, ESP32 drives relays safely (OFF on boot); Raspberry Pi runs Home Assistant + MQTT.

### 1.2 Comparison
Single MCU: best latency/cost, weak for rich services. Processor+controller: MCU keeps GPIO deadlines; hub scales interfaces via MQTT.

### 1.3 Advantages / Limitations
Pros: separation of concerns, multi-UI, observability. Cons: power/cost, network dependence, integration complexity.

### 1.4 Justification
ESP32 + Pi matches processing + real-time control for phone/web/voice appliance switching (LV prototype).

## Question 2 (15 Marks) — Mobile Robot Architecture

See generated Fig. 2.1 in the PDF. MCU (STM32F407 or ESP32) + ultrasonic/LiDAR/IMU/encoders/bumper + dual H-bridge + UART/I2C/SPI/Wi-Fi/(CAN).

## Question 3 (25 Marks) — Smart Home Dual-Control Prototype

Architecture Fig. 3.1; firmware MQTT GPIO26 active-LOW; HA + Mosquitto; tests for boot safety, MQTT, HA, LWT; challenges (2.4 GHz, brown-out, pin remap, USB mic).

### Firmware excerpt
```c
{CODE_SIM}
```

## References
Espressif ESP32; STM32F407; MQTT; Home Assistant MQTT; ROC303A notes; Smart Home Dual-Control lab docs.
"""
    MD_PATH.write_text(md, encoding="utf-8")
    return MD_PATH


def main():
    q2 = make_q2_diagram()
    q3 = make_q3_diagram()
    photo = make_photo_placeholder()
    pdf, downloads = make_pdf(q2, q3, photo)
    docx = make_docx()
    md = make_md()
    print("PDF:", pdf)
    print("PDF copy:", downloads)
    print("DOCX:", docx)
    print("MD:", md)


if __name__ == "__main__":
    main()
