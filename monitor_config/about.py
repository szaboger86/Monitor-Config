# -*- coding: utf-8 -*-
"""
Névjegy ablak — a főablak címsorának „i” gombjával nyílik.

A megjelenített szöveg (HTML) az AboutDialog.__init__-ben van; a verzió és
a program neve a version_info.py-ból jön, azt itt nem kell kézzel frissíteni.
"""

from __future__ import annotations

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QFrame, QTextBrowser, QVBoxLayout

from .config import LOG_FILE_PATH
from .version_info import APP_NAME, APP_VERSION, is_installed_instance


class AboutDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Névjegy – {APP_NAME}")
        self.setModal(True)
        self.setMinimumSize(420, 380)

        origin = "telepített (.deb)" if is_installed_instance() else "fejlesztői forrás"

        text = f"""
<h2 style="margin-bottom:0">{APP_NAME}</h2>
<div>Verzió: <b>{APP_VERSION}</b></div>
<div>Futási hely: <b>{origin}</b></div>
<p><b>Lenovo-ThinkPad</b> laptop-hoz tartozik</p>
<hr/>
<p>Gyors kijelző-profil váltó KDE Wayland/X11 környezethez.</p>

<ul>
  <li>KDE X11/Wayland: <code>kscreen-doctor</code> (ID-alapú)</li>
  <li>Értesítés: libnotify/KNotification</li>
  <li>Automatikus felismerés</li>
  <li>Napló: <code>{LOG_FILE_PATH}</code></li>
</ul>
<small>&copy; 2026. szeptember – saját használatra</small>
"""
        view = QTextBrowser(self)
        view.setOpenExternalLinks(True)
        view.setHtml(text)
        view.setFrameShape(QFrame.Shape.NoFrame)

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, parent=self)
        btns.button(QDialogButtonBox.StandardButton.Close).setText("Bezárás")
        btns.rejected.connect(self.reject)

        lay = QVBoxLayout(self)
        lay.addWidget(view)
        lay.addWidget(btns)
