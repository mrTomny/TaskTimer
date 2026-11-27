#athena_visual.py

import math
import random

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QPainter, QPixmap, QColor, QTransform, QPen, QLinearGradient, QRadialGradient, QPainterPath
from PyQt6.QtWidgets import QWidget


class AthenaVisualWidget(QWidget):
    def __init__(self, image_path, parent=None):
        super().__init__(parent)

        self.pixmap = QPixmap(image_path)
        self.phase = 0.0
        self.state = "idle"

        self.particles = [
            [
                random.random(),
                random.random(),
                random.uniform(0.2, 1.0),
                random.uniform(-0.002, 0.002)
            ]
            for _ in range(42)
        ]

        self.setMinimumSize(300, 260)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, False)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._animate)
        self.timer.start(30)

    def set_state(self, state):
        if state not in ("idle", "thinking", "speaking"):
            return

        self.state = state

        if state == "thinking":
            self.phase += 0.7
        elif state == "speaking":
            self.phase += 1.4

        self.update()

    def _animate(self):
        speed = {
            "idle": 0.018,
            "thinking": 0.040,
            "speaking": 0.072,
        }.get(self.state, 0.018)

        self.phase = (self.phase + speed) % (math.pi * 2)

        particle_speed = {
            "idle": 0.0015,
            "thinking": 0.0028,
            "speaking": 0.0045,
        }.get(self.state, 0.0015)

        drift = {
            "idle": 0.002,
            "thinking": 0.004,
            "speaking": 0.008,
        }.get(self.state, 0.002)

        for p in self.particles:
            p[0] += p[3] * (1.0 + drift)
            p[1] -= particle_speed

            if p[0] < 0 or p[0] > 1:
                p[3] *= -1

            if p[1] < 0:
                p[1] = 1.0
                p[0] = random.random()

        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        w = self.width()
        h = self.height()
        pulse = (math.sin(self.phase) + 1.0) * 0.5

        if self.state == "idle":
            glow_alpha = int(38 + pulse * 28)
            image_breath = 0.010
            particle_boost = 0
            line_alpha = 40
        elif self.state == "thinking":
            glow_alpha = int(75 + pulse * 55)
            image_breath = 0.022
            particle_boost = 45
            line_alpha = 75
        else:
            glow_alpha = int(105 + pulse * 75)
            image_breath = 0.032
            particle_boost = 95
            line_alpha = 110

        # =========================================================
        # ОСНОВНОЕ СВЕЧЕНИЕ
        # =========================================================
        painter.setPen(Qt.PenStyle.NoPen)

        gradient = QLinearGradient(w * 0.02, 0, w * 0.96, 0)
        gradient.setColorAt(0.00, QColor(10, 40, 110, 8))
        gradient.setColorAt(0.18, QColor(15, 65, 170, int(glow_alpha * 0.12)))
        gradient.setColorAt(0.36, QColor(20, 85, 210, int(glow_alpha * 0.22)))
        gradient.setColorAt(0.54, QColor(25, 100, 245, int(glow_alpha * 0.32)))
        gradient.setColorAt(0.72, QColor(35, 115, 255, int(glow_alpha * 0.40)))
        gradient.setColorAt(1.00, QColor(45, 125, 255, int(glow_alpha * 0.46)))

        painter.setBrush(gradient)
        painter.drawRect(0, 0, w, h)

        core_gradient = QRadialGradient(w * 0.72, h * 0.43, w * 0.42)
        core_gradient.setColorAt(0.00, QColor(45, 135, 255, int(glow_alpha * 0.42)))
        core_gradient.setColorAt(0.35, QColor(35, 110, 255, int(glow_alpha * 0.24)))
        core_gradient.setColorAt(0.68, QColor(35, 90, 220, int(glow_alpha * 0.10)))
        core_gradient.setColorAt(1.00, QColor(20, 70, 180, 0))

        painter.setBrush(core_gradient)
        painter.drawEllipse(int(w * 0.22), int(h * 0.03), int(w * 0.86), int(h * 0.90))

        painter.setBrush(QColor(140, 45, 255, int(20 + pulse * 22 + particle_boost * 0.15)))
        painter.drawEllipse(int(w * 0.58), int(h * 0.12), int(w * 0.30), int(h * 0.58))

        # =========================================================
        # ЧАСТИЦЫ
        # =========================================================
        for x, y, alpha, vx in self.particles:
            px = w * 0.34 + x * w * 0.60
            py = h * 0.08 + y * h * 0.76

            wave = math.sin(self.phase * (2.0 if self.state != "idle" else 1.0) + x * 8 + y * 4)
            visibility = 0.5 + 0.5 * wave
            a = int(38 + 82 * visibility + particle_boost)
            radius = 0.8 + alpha * 1.6 + (0.8 if self.state == "speaking" else 0)

            painter.setPen(QPen(QColor(70, 180, 255, max(8, int(a * 0.35))), 1.0))
            trail = h * (0.012 + alpha * 0.018 + (0.008 if self.state == "speaking" else 0.0))
            painter.drawLine(int(px), int(py + trail), int(px - vx * w * 1.8), int(py))

            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(75, 195, 255, min(255, a)))
            painter.drawEllipse(int(px), int(py), int(radius), int(radius))

        # =========================================================
        # ЭНЕРГЕТИЧЕСКИЕ ПОТОКИ
        # =========================================================
        for i in range(3):
            y = h * (0.28 + i * 0.18)
            wave_speed = 0.55 if self.state == "idle" else 1.05 if self.state == "thinking" else 1.75
            amplitude = 7 if self.state == "idle" else 15 if self.state == "thinking" else 25
            wave = math.sin(self.phase * wave_speed + i * 1.4)
            shift = wave * amplitude

            path = QPainterPath()
            path.moveTo(w * 0.08, y + shift * 0.35)
            path.cubicTo(w * 0.22, y - 28 + shift, w * 0.34, y + 34 - shift, w * 0.50, y + shift * 0.35)
            path.cubicTo(w * 0.62, y - 28 + shift, w * 0.72, y + 18 - shift, w * 0.86, y - 6 + shift * 0.25)

            alpha = int(42 + i * 10) if self.state == "idle" else int(68 + i * 14) if self.state == "thinking" else int(105 + i * 18)

            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(65, 175, 255, int(alpha * 0.24)), 4.0 if self.state == "idle" else 5.0 if self.state == "thinking" else 6.0))
            painter.drawPath(path)

            painter.setPen(QPen(QColor(80, 190, 255, alpha), 1.0 if self.state == "idle" else 1.4 if self.state == "thinking" else 1.7))
            painter.drawPath(path)

        # =========================================================
        # ВИЗУАЛЬНЫЙ ЭФФЕКТ РЕЧИ
        # =========================================================
        if self.state == "speaking":
            center_x = int(w * 0.78)
            center_y = int(h * 0.38)

            for i in range(4):
                wave = (pulse + i * 0.22) % 1.0
                radius_x = int(18 + wave * 92 + i * 5)
                radius_y = int(11 + wave * 52 + i * 4)
                alpha = int(110 * (1.0 - wave) * (1.0 - i * 0.10))

                painter.setPen(QPen(QColor(95, 220, 255, max(0, alpha)), 1.5))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawEllipse(center_x - radius_x, center_y - radius_y, radius_x * 2, radius_y * 2)

        # =========================================================
        # ЭНЕРГЕТИЧЕСКОЕ ЯДРО
        # =========================================================
        core_pulse = (math.sin(self.phase * 1.15) + 1.0) * 0.5

        painter.setPen(Qt.PenStyle.NoPen)

        painter.setBrush(QColor(55, 150, 255, int(18 + core_pulse * 14 + particle_boost * 0.08)))
        painter.drawEllipse(int(w * 0.64), int(h * 0.20), int(w * 0.28), int(h * 0.46))

        painter.setBrush(QColor(100, 70, 255, int(12 + core_pulse * 10)))
        painter.drawEllipse(int(w * 0.69), int(h * 0.25), int(w * 0.18), int(h * 0.34))

        # =========================================================
        # ВРАЩАЮЩИЙСЯ ЭНЕРГЕТИЧЕСКИЙ КОНТУР
        # =========================================================
        orbit_speed = 0.18 if self.state == "idle" else 0.42 if self.state == "thinking" else 0.72
        orbit_angle = self.phase * orbit_speed
        center_x = w * 0.78
        center_y = h * 0.43
        orbit_w = w * 0.42
        orbit_h = h * 0.62

        painter.save()
        painter.translate(center_x, center_y)
        painter.rotate(math.degrees(orbit_angle))
        painter.setBrush(Qt.BrushStyle.NoBrush)

        orbit_alpha = int(65 + pulse * 25 + particle_boost * 0.12)

        painter.setPen(QPen(QColor(75, 195, 255, orbit_alpha), 1.4 if self.state == "idle" else 1.8))
        painter.drawArc(int(-orbit_w / 2), int(-orbit_h / 2), int(orbit_w), int(orbit_h), 25 * 16, 105 * 16)
        painter.drawArc(int(-orbit_w / 2), int(-orbit_h / 2), int(orbit_w), int(orbit_h), 205 * 16, 95 * 16)

        painter.setPen(QPen(QColor(150, 80, 255, int(45 + pulse * 20)), 1.0))
        painter.drawArc(int(-orbit_w * 0.40), int(-orbit_h * 0.40), int(orbit_w * 0.80), int(orbit_h * 0.80), 75 * 16, 120 * 16)

        painter.restore()

        # =========================================================
        # ОРЕОЛ ХРОНЫ
        # =========================================================
        center_x = int(w * 0.78)
        center_y = int(h * 0.43)

        for i in range(3):
            pulse_offset = math.sin(self.phase * (0.8 + i * 0.18) + i) * 4
            radius_x = int(w * (0.17 + i * 0.045) + pulse_offset)
            radius_y = int(h * (0.27 + i * 0.055) + pulse_offset * 0.7)
            alpha = int(line_alpha * (0.75 - i * 0.18) * (0.85 + pulse * 0.25))

            painter.setPen(QPen(QColor(75, 185, 255, max(8, alpha)), 1.0 if i == 0 else 0.8))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(center_x - radius_x, center_y - radius_y, radius_x * 2, radius_y * 2)

        # =========================================================
        # АНІМАЦИЯ САМОЙ ХРОНЫ
        # =========================================================
        breath = math.sin(self.phase * (0.9 if self.state == "idle" else 1.25 if self.state == "thinking" else 1.7)) * image_breath
        shift_x = math.sin(self.phase * 0.7) * (2 if self.state == "idle" else 4 if self.state == "thinking" else 7)
        shift_y = math.cos(self.phase * 0.8) * (1.5 if self.state == "idle" else 3 if self.state == "thinking" else 5)
        scale = 1.0 + breath

        if not self.pixmap.isNull():
            reference_w = max(w, 470)
            target_w = int(reference_w * 0.82 * scale)
            target_h = int(h * 1.04 * scale)

            scaled = self.pixmap.scaled(target_w, target_h, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)

            x = int(w - scaled.width() * 0.90 + shift_x)
            y = int(h - scaled.height() - h * 0.06 + shift_y)

            glow_opacity = {
                "idle": 0.24 + pulse * 0.06,
                "thinking": 0.42 + pulse * 0.12,
                "speaking": 0.60 + pulse * 0.18,
            }.get(self.state, 0.24)

            painter.setOpacity(glow_opacity * 0.28)
            painter.drawPixmap(x - 16, y, scaled)
            painter.drawPixmap(x + 16, y, scaled)
            painter.drawPixmap(x, y - 14, scaled)
            painter.drawPixmap(x, y + 14, scaled)

            painter.setOpacity(glow_opacity * 0.32)
            painter.drawPixmap(x - 7, y - 5, scaled)

            painter.setOpacity(glow_opacity)
            painter.drawPixmap(x, y, scaled)

            painter.setOpacity(1.0)
            painter.drawPixmap(x, y, scaled)

        painter.end()