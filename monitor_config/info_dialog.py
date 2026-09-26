# -*- coding: utf-8 -*-
"""
Információ ablak — a főablak címsorának „i” gombjával nyílik.

A stabil (.deb) és az Előzetes (preview) változat viszonyát, az Előzetes
frissítésének módját és a fontosabb helyeket (napló, beállítások) írja le.
A Névjegy (verzió, program leírása) külön ablak: about.py.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QFrame, QTextBrowser, QVBoxLayout

from .config import STATE_DIR
from .version_info import APP_NAME, APP_VERSION, IS_PREVIEW, get_origin_label

# Az install_preview.sh írja a telepített Előzetes gyökerébe: "<ág> @ <commit>".
PREVIEW_SOURCE_FILE = Path(__file__).resolve().parent.parent / "PREVIEW_SOURCE"


def _preview_source() -> str | None:
    try:
        return PREVIEW_SOURCE_FILE.read_text(encoding="utf-8").strip() or None
    except OSError:
        return None


class InfoDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Információ – {APP_NAME}")
        self.setModal(True)
        self.setMinimumSize(560, 520)

        current = f"<b>{get_origin_label()}</b>, {APP_VERSION}"
        source = _preview_source() if IS_PREVIEW else None
        if source:
            current += f" <small>(forrás: <code>{source}</code>)</small>"

        text = f"""
<h3 style="margin-bottom:0">Most fut: {current}</h3>
<p>Napló: <code>{STATE_DIR}</code></p>

<h3>Stabil és Előzetes változat</h3>
<table cellspacing="0" cellpadding="4" border="1" style="border-collapse:collapse">
  <tr><th></th><th>Stabil</th><th>Előzetes</th></tr>
  <tr><td>Mire való</td><td>napi használat</td><td>új fejlesztések kipróbálása</td></tr>
  <tr><td>Honnan</td><td><code>.deb</code> csomag</td>
      <td><code>Lenovo-ThinkPad-dev</code> ág pillanatképe</td></tr>
  <tr><td>Indítás</td><td>menü: „Monitor Config”, <b>Super+P</b>, panel-widget</td>
      <td>menü / asztal: „Monitor Config (Előzetes)”</td></tr>
  <tr><td>Program helye</td><td><code>/usr/share/monitor-config/</code></td>
      <td><code>~/.local/share/monitor-config-preview/</code></td></tr>
  <tr><td>Napló</td><td><code>~/.local/state/monitor-config/</code></td>
      <td><code>~/.local/state/monitor-config-preview/</code></td></tr>
</table>
<p>A két változat egymástól függetlenül fut, egymás fájljaihoz nem nyúlnak.
A kijelzőfelvétel és a beállítások (<code>~/.config/monitor-config/</code>)
<b>közösek</b>, mert ugyanarra a gépre vonatkoznak.</p>

<h3>Az Előzetes frissítése</h3>
<p>Az Előzetes egy <b>pillanatkép</b>: a telepítés pillanatában érvényes
állapotot tartalmazza. A repóban végzett szerkesztés, commit vagy ágváltás
<b>nem</b> hat rá magától. Frissítés:</p>
<ol>
  <li>A változást commitold a <code>Lenovo-ThinkPad-dev</code> ágra
      (a commitolatlan módosítások nem kerülnek át).</li>
  <li>Futtasd újra a telepítőt a repó gyökeréből:<br/>
      <code>packaging/preview/install_preview.sh</code></li>
  <li>Indítsd újra az Előzetest.</li>
</ol>
<p>Más ágból / commitból: <code>install_preview.sh &lt;ág&gt;</code><br/>
Eltávolítás: <code>install_preview.sh --remove</code> (a napló megmarad).</p>

<h3>A Stabil frissítése</h3>
<p>Ha az Előzetes beválik: a <code>Lenovo-ThinkPad-dev</code> ág átkerül a
<code>Lenovo-ThinkPad-main</code> ágra, abból készül az új <code>.deb</code>,
és annak telepítése frissíti a Stabil változatot (és a panel-widgetet).</p>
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
