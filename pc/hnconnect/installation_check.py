"""Exercise the frozen Mac application's actual imports, window and native backdrop."""
import json
import os
from pathlib import Path
import tempfile


def verify(report: Path) -> int:
    report.write_text(json.dumps({'pid': os.getpid(), 'state': 'starting'}), encoding='utf-8')
    from PySide6.QtCore import QSettings, QTimer
    from PySide6.QtWidgets import QApplication
    from . import __version__
    from .app import GlassWindow

    app = QApplication([])
    with tempfile.TemporaryDirectory() as settings:
        preferences = QSettings(str(Path(settings)/'preferences.ini'), QSettings.Format.IniFormat)
        window = GlassWindow(settings=preferences)
        window.auto.setChecked(False)

        def finish():
            try:
                assert QApplication.platformName() == 'cocoa', 'Plugin Cocoa indisponible'
                assert hasattr(window, '_native_glass'), window.glass_label.text()
                assert not window._native_glass.window().isOpaque(), 'Fenêtre opaque'
                backdrop = window._native_glass
                content = backdrop.window().contentView()
                assert backdrop.superview() == content.superview(), 'Le flou recouvre le contenu Qt'
                siblings = list(content.superview().subviews())
                assert siblings.index(backdrop) < siblings.index(content), 'Le flou est devant l’interface'
                assert window.table.columnCount() == 3
                assert not window.grab().isNull(), 'Rendu de fenêtre vide'
                report.write_text(json.dumps({'version': __version__, 'native_glass': True}), encoding='utf-8')
                result = 0
            except Exception as error:
                report.write_text(json.dumps({'error': str(error)}), encoding='utf-8')
                result = 1
            window.close()
            app.exit(result)

        window.show()
        QTimer.singleShot(500, finish)
        return app.exec()
