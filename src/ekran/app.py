"""Grafik arayüz giriş noktası (sistem tepsisi). 1. adımda doldurulacak."""

from __future__ import annotations

import sys


def main() -> int:
    from PySide6.QtWidgets import QApplication, QMessageBox

    _app = QApplication(sys.argv)  # referans tutulmalı, yoksa Qt nesnesi silinir
    QMessageBox.information(None, "ekran", "Arayüz henüz yazılmadı (yol haritası 1. adım).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
