"""Exercise the real GUI worker against the same C server used on Wii."""
from pathlib import Path
import os
import socket
import subprocess
import sys
import tempfile
import time
import faulthandler
faulthandler.enable()
faulthandler.dump_traceback_later(30, repeat=True)
native_macos = sys.platform == 'darwin' and '--native-macos' in sys.argv
os.environ['QT_QPA_PLATFORM'] = 'cocoa' if native_macos else 'offscreen'
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'pc'))
from PySide6.QtCore import QSettings, QEventLoop, QTimer
from PySide6.QtWidgets import QApplication
from hnconnect.app import GlassWindow
print('GUI : initialisation Qt', flush=True)
app = QApplication([])


def wait_for(predicate, message):
    print('GUI : ' + message, flush=True)
    if predicate():
        return
    # Cocoa needs a real Qt event loop, including on Intel hosted runners.
    loop = QEventLoop()
    poll = QTimer()
    poll.setInterval(10)
    poll.timeout.connect(lambda: loop.quit() if predicate() else None)
    deadline = QTimer()
    deadline.setSingleShot(True)
    deadline.timeout.connect(loop.quit)
    poll.start()
    deadline.start(10000)
    loop.exec()
    poll.stop()
    deadline.stop()
    assert predicate(), message


def exercise():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for name in ('sd','usb','out','settings'):
            (root/name).mkdir()
        QSettings.setDefaultFormat(QSettings.Format.IniFormat)
        QSettings.setPath(QSettings.Format.IniFormat,QSettings.Scope.UserScope,str(root/'settings'))
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0))
            port = sock.getsockname()[1]
        server = subprocess.Popen([str(ROOT/'build/hn-simulator'),str(root/'sd'),str(root/'usb'),str(port),'123456'])
        (root/'sd/apps').mkdir()
        (root/'sd/README.txt').write_text('Visible immediately after connecting')
        print('GUI : construction de la fenêtre', flush=True)
        window = GlassWindow()
        window.auto.setChecked(False)
        try:
            print('GUI : affichage de la fenêtre', flush=True)
            window.show()
            if native_macos:
                wait_for(lambda: hasattr(window, '_native_glass'), 'Flou natif macOS indisponible')
                assert window.glass_label.text() == 'Verre natif macOS'
                assert not window._native_glass.window().isOpaque()
            window.host.setText('127.0.0.1')
            window.port.setValue(port)
            window.code.setText('123456')
            time.sleep(.05)
            window.connect_wii()
            wait_for(lambda:not window.busy and window.connected,'Connexion GUI impossible')
            assert window.list_ready
            assert {e.name for e in window.entries} == {'apps','README.txt'}
            assert '2 élément(s) affiché(s)' == window.transfer_label.text()
            window.check_connection()
            wait_for(lambda:not window.busy,'Heartbeat GUI bloqué')
            assert window.connected and window.table.rowCount()==2
            payload = root/'été.bin'
            payload.write_bytes(os.urandom(256*1024))
            window.table.files_dropped.emit([payload])
            wait_for(lambda:not window.busy,'Envoi GUI bloqué')
            assert (root/'sd/été.bin').read_bytes() == payload.read_bytes()
            assert window.table.rowCount() == 3
            file_row = next(i for i,e in enumerate(window.entries) if e.name == payload.name)
            window.table.selectRow(file_row)
            window.submit('download',root/'out',window.remote,window.selected())
            wait_for(lambda:not window.busy,'Récupération GUI bloquée')
            assert (root/'out/été.bin').read_bytes() == payload.read_bytes()
            window.submit('mkdir','/sd/Nouveau dossier')
            wait_for(lambda:not window.busy,'Création GUI bloquée')
            assert (root/'sd/Nouveau dossier').is_dir()
            window.submit('rename','/sd/Nouveau dossier','/sd/Renommé')
            wait_for(lambda:not window.busy,'Renommage GUI bloqué')
            assert (root/'sd/Renommé').is_dir()
            window.submit('delete','/sd/Renommé')
            wait_for(lambda:not window.busy,'Suppression GUI bloquée')
            assert not (root/'sd/Renommé').exists()
            window.grab().save(str(ROOT/'build/pc-connected.png'))
            server.terminate()
            server.wait(timeout=5)
            window.check_connection()
            wait_for(lambda:not window.busy,'Détection déconnexion GUI bloquée')
            assert not window.connected and window.table.rowCount()==0
            print('GUI : liste initiale, heartbeat, transferts, dossiers et déconnexion OK')
        finally:
            window.worker.client.abort()
            wait_for(lambda:not window.busy,'Fermeture GUI bloquée')
            window.close()
            server.terminate()
            server.wait(timeout=5)


def run_check():
    try:
        exercise()
    except BaseException:
        import traceback
        traceback.print_exc()
        app.exit(1)
    else:
        app.exit(0)


app.setQuitOnLastWindowClosed(False)
QTimer.singleShot(0, run_check)
raise SystemExit(app.exec())
