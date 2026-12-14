"""Render the real Qt window offscreen without altering user settings."""
from pathlib import Path
import os
import sys
import tempfile
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'pc'))
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication
from hnconnect.app import GlassWindow
app = QApplication([])
with tempfile.TemporaryDirectory() as tmp:
    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, tmp)
    window = GlassWindow()
    window.auto.setChecked(False)
    window.show()
    assert window.table.columnCount() == 3
    assert window.worker.thread() == window.thread
    (ROOT/'build').mkdir(exist_ok=True)
    assert window.grab().save(str(ROOT/'build/pc-preview.png'))
    assert not window.pc_update.isEnabled()
    window.close()
print('GUI réelle créée, rendue et fermée sans erreur')
