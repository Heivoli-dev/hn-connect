"""Exercise the real GUI worker against the same C server used on Wii."""
from pathlib import Path
import os
import socket
import subprocess
import sys
import tempfile
import time
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'pc'))
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication
from hnconnect.app import GlassWindow
app = QApplication([])


def wait_for(predicate, message):
    start = time.monotonic()
    while time.monotonic() - start < 10:
        app.processEvents()
        if predicate():
            return
        time.sleep(.01)
    raise AssertionError(message)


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
    window = GlassWindow()
    window.auto.setChecked(False)
    try:
        window.show()
        window.host.setText('127.0.0.1')
        window.port.setValue(port)
        window.code.setText('123456')
        time.sleep(.05)
        window.connect_wii()
        wait_for(lambda:not window.busy and window.connected,'Connexion GUI impossible')
        payload = root/'été.bin'
        payload.write_bytes(os.urandom(256*1024))
        window.table.files_dropped.emit([payload])
        wait_for(lambda:not window.busy,'Envoi GUI bloqué')
        assert (root/'sd/été.bin').read_bytes() == payload.read_bytes()
        assert window.table.rowCount() == 1
        window.table.selectRow(0)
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
        print('GUI : connexion, dépôt de fichier, aller-retour, création, renommage, suppression OK')
    finally:
        window.worker.client.abort()
        wait_for(lambda:not window.busy,'Fermeture GUI bloquée')
        window.close()
        server.terminate()
        server.wait(timeout=5)
