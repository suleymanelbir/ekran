"""README görsellerini üretir: docs/img/*.png.

Gerçek ekran kullanılmaz: videolar FFmpeg'in test deseninden (testsrc2) üretilir,
pencereler ekrana çizilmeden yakalanır. Çalıştırma:

    .venv\\Scripts\\python.exe tools\\readme_images.py
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import time
from pathlib import Path

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPainterPath
from PySide6.QtWidgets import QApplication

OUT = Path(__file__).resolve().parents[1] / "docs" / "img"


def pump(app: QApplication, seconds: float) -> None:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.02)


K, F, S, N, V, C, T = "#c586c0", "#dcdcaa", "#ce9178", "#569cd6", "#9cdcfe", "#6a9955", "#d4d4d4"
# her satır: (renk, metin) parçaları
CODE = [
    [(C, "# Demo kaydı: kaydet → kırp → n8n'e gönder")],
    [],
    [(K, "import"), (T, " subprocess")],
    [],
    [(V, "API_KEY"), (T, " = "), (S, '"sk_live_7f3a9c2e5b1d48aa"')],
    [(V, "WEBHOOK"), (T, " = "), (S, '"https://n8n.ornek.com/webhook/ekran"')],
    [],
    [(N, "def"), (F, " demo_kaydet"), (T, "(sure: "), (N, "int"), (T, " = 60):")],
    [(T, "    subprocess.run([")],
    [(S, '        "ekran-cli"'), (T, ", "), (S, '"record"'), (T, ",")],
    [(S, '        "--duration"'), (T, ", str(sure),")],
    [(S, '        "--audio"'), (T, ", "), (S, '"both"'), (T, ",")],
    [(S, '        "--share"'), (T, ",")],
    [(T, "    ], check="), (N, "True"), (T, ")")],
    [],
    [(K, "if"), (T, " __name__ == "), (S, '"__main__"'), (T, ":")],
    [(T, "    demo_kaydet()")],
]
SECRET_LINES = (4, 5)  # bulanıklaştırma örneğinde gizlenecek değerler


def editor_frame(path: Path) -> tuple[QImage, list[QRect]]:
    """Kod editörüne benzeyen yapay kare (gerçek ekran değil) ve gizli değerlerin yerleri."""
    from PySide6.QtGui import QFont

    w, h = 1280, 720
    img = QImage(w, h, QImage.Format_RGB32)
    img.fill(QColor("#1e1e1e"))
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    p.fillRect(0, 0, w, 34, QColor("#2d2d30"))
    p.fillRect(0, 34, 56, h - 34, QColor("#252526"))
    p.setFont(QFont("Segoe UI", 10))
    p.fillRect(56, 0, 190, 34, QColor("#1e1e1e"))
    p.setPen(QColor("#ffffff"))
    p.drawText(QRect(72, 0, 170, 34), Qt.AlignVCenter, "demo_kaydet.py")
    p.setPen(QColor("#8a8a8a"))
    p.drawText(QRect(262, 0, 170, 34), Qt.AlignVCenter, "README.md")
    p.setFont(QFont("Consolas", 15))
    fm = p.fontMetrics()
    line_h = fm.height() + 8
    secrets: list[QRect] = []
    for n, parts in enumerate(CODE):
        top = 34 + 20 + n * line_h
        base = top + fm.ascent()
        p.setPen(QColor("#6e7681"))
        p.drawText(QRect(0, top, 44, line_h), Qt.AlignRight, str(n + 1))
        x = 80
        for color, text in parts:
            p.setPen(QColor(color))
            p.drawText(x, base, text)
            adv = fm.horizontalAdvance(text)
            if n in SECRET_LINES and color == S:
                secrets.append(QRect(x - 6, top - 4, adv + 12, fm.height() + 8))
            x += adv
    p.end()
    img.save(str(path))
    return img, secrets


def make_video(path: Path, frame: Path, seconds: int = 12) -> None:
    from ekran.ffmpeg import find_ffmpeg

    subprocess.run(
        [str(find_ffmpeg()), "-hide_banner", "-loglevel", "error", "-y",
         "-loop", "1", "-framerate", "30", "-t", str(seconds), "-i", str(frame),
         "-f", "lavfi", "-i", f"sine=f=330:d={seconds}",
         "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "aac",
         "-shortest", str(path)],
        check=True,
    )


def pump_until(app: QApplication, cond, timeout: float = 30.0) -> bool:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        app.processEvents()
        if cond():
            pump(app, 0.3)
            return True
        time.sleep(0.05)
    return False


def save(widget, name: str) -> QImage:
    img = widget.grab().toImage()
    img.save(str(OUT / name))
    print("yazıldı:", OUT / name, img.width(), "x", img.height())
    return img


def rounded(img: QImage, radius: int = 14) -> QImage:
    out = QImage(img.size(), QImage.Format_ARGB32_Premultiplied)
    out.fill(Qt.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(0, 0, img.width(), img.height(), radius, radius)
    p.setClipPath(path)
    p.drawImage(0, 0, img)
    p.end()
    return out


def hero(frame: QImage, bar: QImage, toast: QImage) -> None:
    """Masaüstü gibi: test deseni üstünde kayıt çerçevesi, üstte kayıt çubuğu, sağ altta kart."""
    w, h = 1400, 820
    img = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    g = QLinearGradient(0, 0, w, h)
    g.setColorAt(0, QColor("#1b2a4a"))
    g.setColorAt(1, QColor("#0f1115"))
    p.fillRect(img.rect(), g)
    area = QRect(150, 120, 860, 484)
    p.drawImage(area, frame.scaled(area.size(), Qt.IgnoreAspectRatio, Qt.SmoothTransformation))
    from ekran.ui import theme

    pen = p.pen()
    pen.setColor(QColor(theme.RECORD))
    pen.setWidth(3)
    pen.setStyle(Qt.DashLine)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    p.drawRect(area.adjusted(-2, -2, 2, 2))
    p.drawImage(QPoint(area.center().x() - bar.width() // 2, 40), rounded(bar))
    p.drawImage(QPoint(w - toast.width() - 40, h - toast.height() - 40), rounded(toast))
    p.end()
    img.save(str(OUT / "hero.png"))
    print("yazıldı:", OUT / "hero.png")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    app = QApplication(sys.argv)
    from ekran.config import Settings
    from ekran.ui.blur import BlurDialog
    from ekran.ui.notify import DoneToast
    from ekran.ui.overlay import RecordingBar
    from ekran.ui.settings import SettingsDialog
    from ekran.ui.trim import TrimDialog

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        video = tmp / "demo_2026-12-14.mp4"
        frame_png = tmp / "editor.png"
        frame, secrets = editor_frame(frame_png)
        make_video(video, frame_png)

        bar = RecordingBar("Ctrl+Shift+R")
        bar.set_audio(system=True, mic=True)
        bar.set_recording(83.0)
        bar.set_mic_level(-18.0)
        bar.show()
        pump(app, 0.3)
        bar_img = save(bar, "kayit-cubugu.png")
        bar.close()

        toast = DoneToast(video, 83.0, can_share=True, can_blur=True)
        toast.show()
        pump(app, 0.3)
        toast_img = save(toast, "kayit-karti.png")
        toast.close()

        trim = TrimDialog(video)
        trim.show()
        trim.bar.move_handle(0, int(trim.bar.maximum * 0.18))
        trim.bar.move_handle(1, int(trim.bar.maximum * 0.74))
        trim.bar.active = 0
        trim._on_range(0)
        ok = pump_until(app, lambda: trim.view.pixmap() is not None and not trim.view.pixmap().isNull())
        print("kırpma önizlemesi:", ok)
        save(trim, "kirpma.png")
        trim.close()

        blur = BlurDialog(video)
        blur.show()
        print("bulanık önizleme:", pump_until(app, lambda: blur.canvas.frame is not None))
        canvas = blur.canvas
        from ekran.convert import Box

        # API anahtarı ve webhook adresinin değerleri (kare ile video aynı boyutta)
        for r in secrets:
            canvas.boxes.append(Box(r.x(), r.y(), r.width(), r.height()))
        canvas.changed.emit()
        canvas.update()
        pump(app, 0.5)
        save(blur, "bulaniklastirma.png")
        blur.close()

        s = Settings(output_dir=Path("C:/Kullanicilar/sen/Videolar/ekran"), share_enabled=True,
                     share_target="webhook", webhook_url="https://n8n.ornek.com/webhook/ekran",
                     share_auto=True)
        dlg = SettingsDialog(s)
        dlg.show()
        pump(app, 0.3)
        save(dlg, "ayarlar.png")
        dlg.tabs.setCurrentIndex(1)
        pump(app, 0.3)
        save(dlg, "ayarlar-paylasim.png")
        dlg.close()

        hero(frame, bar_img, toast_img)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
