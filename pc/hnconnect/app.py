from __future__ import annotations

from datetime import datetime
from pathlib import Path, PurePosixPath
import socket
import sys
import tempfile
import threading
import time

from PySide6.QtCore import (Qt, QObject, Signal, Slot, QThread, QTimer, QSettings,
                            QPropertyAnimation, QEasingCurve)
from PySide6.QtGui import QColor, QIcon, QPainter, QLinearGradient, QPixmap, QCloseEvent
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem, QHeaderView,
    QAbstractItemView, QProgressBar, QFileDialog, QInputDialog, QMessageBox,
    QFrame, QCheckBox, QGraphicsOpacityEffect)

from . import __version__
from .client import Client, Entry, ProtocolError
from . import updates
from .glass import enable_backdrop


def size_text(size: float) -> str:
    for unit in ('o', 'Ko', 'Mo', 'Go'):
        if size < 1024 or unit == 'Go':
            return f'{size:.1f} {unit}' if unit != 'o' else f'{int(size)} o'
        size /= 1024
    return ''


class Worker(QObject):
    done = Signal(object)
    failed = Signal(str, bool)
    progress = Signal(object, object, float)

    def __init__(self):
        super().__init__()
        self.client = Client()
        self._last_progress = 0.
        self.cancel_event = threading.Event()

    def report(self, done, total, speed):
        if self.cancel_event.is_set():
            raise InterruptedError('Transfert annulé')
        now = time.monotonic()
        if now - self._last_progress >= .07 or done == total:
            self.progress.emit(done, total, speed)
            self._last_progress = now

    @Slot(object)
    def run(self, job):
        try:
            kind, args = job
            self.cancel_event.clear()
            if kind == 'connect':
                self.client.connect(*args)
                result = self.client.version
            elif kind == 'list':
                result = self.client.list(*args)
            elif kind == 'heartbeat':
                result = self.client.heartbeat()
            elif kind == 'upload':
                remote, files = args
                for file in files:
                    if not file.is_file():
                        raise ValueError('Dépose des fichiers. Les dossiers peuvent être créés avec Nouveau dossier.')
                    self.client.upload(file, str(PurePosixPath(remote) / file.name), self.report)
                result = None
            elif kind == 'download':
                folder, remote, entries = args
                for entry in entries:
                    if entry.is_dir:
                        raise ValueError('Sélectionne des fichiers à récupérer')
                    self.client.download(str(PurePosixPath(remote) / entry.name), folder / entry.name, self.report)
                result = None
            elif kind in ('mkdir', 'rename'):
                result = getattr(self.client, kind)(*args)
            elif kind == 'delete':
                for path in args:
                    self.client.delete(path)
                result = None
            elif kind == 'check':
                result = updates.latest()
            elif kind == 'pc_update':
                with tempfile.TemporaryDirectory(prefix='hn-connect-') as tmp:
                    archive = updates.fetch(args[0], Path(tmp), self.report)
                    result = updates.prepare_pc_update(archive)
            elif kind == 'wii_update':
                with tempfile.TemporaryDirectory(prefix='hn-connect-') as tmp:
                    dol = updates.fetch(args[0], Path(tmp), self.report)
                    self.client.install_wii(dol, self.report)
                result = args[1]
            else:
                raise ValueError('Opération inconnue')
            self.done.emit((kind, result))
        except Exception as error:
            disconnected = self.client.sock is None
            if isinstance(error, (OSError, ConnectionError)) and kind not in ('check', 'pc_update'):
                self.client.close()
                disconnected = True
            self.failed.emit(str(error), disconnected)


class FileTable(QTableWidget):
    files_dropped = Signal(object)

    def __init__(self):
        super().__init__(0, 3)
        self.setAcceptDrops(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DropOnly)
        self.setHorizontalHeaderLabels(['Nom', 'Taille', 'Modifié le'])
        self.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.verticalHeader().hide()
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setShowGrid(False)
        self.setAlternatingRowColors(True)

    def dragEnterEvent(self, event):
        if self.isEnabled() and event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dragMoveEvent(self, event):
        self.dragEnterEvent(event)

    def dropEvent(self, event):
        paths = [Path(url.toLocalFile()) for url in event.mimeData().urls() if url.isLocalFile()]
        if paths:
            self.files_dropped.emit(paths)
            event.acceptProposedAction()


class GlassWindow(QWidget):
    request = Signal(object)

    def __init__(self, settings: QSettings | None = None):
        super().__init__()
        self.setWindowTitle('HN Connect — Heivoli Network')
        self.resize(1060, 740)
        self.setMinimumSize(900, 650)
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAcceptDrops(True)
        self.settings = settings if settings is not None else QSettings('Heivoli Network', 'HN Connect')
        self.remote = '/sd'
        self.entries: list[Entry] = []
        self.connected = False
        self.busy = False
        self.list_ready = False
        self.current_job = None
        self.release = None
        self.wii_version = ''
        self.last_check = 0.
        self.pending_auto = False
        self._drag_offset = None
        self._build()
        self.thread = QThread(self)
        self.worker = Worker()
        self.worker.moveToThread(self.thread)
        self.request.connect(self.worker.run)
        self.worker.done.connect(self.completed)
        self.worker.failed.connect(self.failed)
        self.worker.progress.connect(self.progress)
        self.thread.finished.connect(self.worker.deleteLater)
        self.thread.start()
        QTimer.singleShot(100, self.native_glass)
        QTimer.singleShot(1200, lambda: self.check_updates(True))
        self.update_timer = QTimer(self)
        self.update_timer.timeout.connect(lambda: self.check_updates(True))
        self.update_timer.start(60 * 60 * 1000)
        self.heartbeat_timer = QTimer(self)
        self.heartbeat_timer.timeout.connect(self.check_connection)
        self.heartbeat_timer.start(15000)
        self.set_controls()

    def _build(self):
        self.setStyleSheet('''
            QWidget { color: #123457; font-family: "SF Pro Display", "Segoe UI", sans-serif; font-size: 13px; }
            QFrame#panel { background: rgba(255,255,255,118); border: 1px solid rgba(255,255,255,210); border-radius: 20px; }
            QLabel#brand { font-size: 25px; font-weight: 700; }
            QLabel#muted { color: #56718c; font-size: 12px; }
            QLabel#status { background: rgba(207,239,235,180); padding: 8px 13px; border-radius: 15px; }
            QPushButton { background: rgba(255,255,255,145); border: 1px solid rgba(255,255,255,225); padding: 9px 14px; border-radius: 11px; }
            QPushButton:hover { background: rgba(255,255,255,230); border-color: #9ccfff; }
            QPushButton:pressed { background: #d3e8fc; }
            QPushButton:disabled { color: #7e94a9; background: rgba(240,245,250,100); }
            QPushButton#primary { color: white; background: #087cfa; border-color: #63b5ff; font-weight: 600; }
            QPushButton#storage { text-align: left; padding: 13px; }
            QPushButton#storage:checked { color: white; background: #087cfa; border: 1px solid #65b5ff; }
            QLineEdit, QSpinBox { background: rgba(255,255,255,170); border: 1px solid #c0d8ed; border-radius: 9px; padding: 8px; selection-background-color: #1687ff; }
            QTableWidget { background: rgba(255,255,255,85); alternate-background-color: rgba(227,240,251,90); border: 1px solid #c9dfee; border-radius: 12px; }
            QTableWidget::item { padding: 9px; border: none; }
            QTableWidget::item:selected { background: #c3e1ff; color: #073965; }
            QHeaderView::section { background: #e7f2fb; color: #45617c; border: none; padding: 10px; }
            QProgressBar { background: rgba(163,201,222,100); border: none; border-radius: 5px; height: 9px; }
            QProgressBar::chunk { background: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #1286ff,stop:1 #06cce6); border-radius: 5px; }
            QCheckBox { spacing: 7px; }
        ''')
        outer = QVBoxLayout(self)
        outer.setContentsMargins(26, 22, 26, 22)
        outer.setSpacing(16)
        header = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(QPixmap(str(Path(__file__).parent / 'assets/logo.png')).scaled(
            64, 64, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        self.setWindowIcon(QIcon(str(Path(__file__).parent / 'assets/logo.png')))
        header.addWidget(logo)
        titles = QVBoxLayout()
        titles.addWidget(self.label('HN Connect', 'brand'))
        titles.addWidget(self.label('Heivoli Network', 'muted'))
        header.addLayout(titles)
        header.addStretch()
        self.status = self.label('○  Hors connexion', 'status')
        header.addWidget(self.status)
        minimize = QPushButton('−')
        minimize.setAccessibleName('Réduire la fenêtre')
        minimize.clicked.connect(self.showMinimized)
        close = QPushButton('×')
        close.setAccessibleName('Fermer la fenêtre')
        close.clicked.connect(self.close)
        header.addWidget(minimize)
        header.addWidget(close)
        outer.addLayout(header)
        connect_panel, connect_layout = self.panel(horizontal=True)
        self.host = QLineEdit(str(self.settings.value('host', '')))
        self.host.setPlaceholderText('Adresse IP de la Wii')
        self.host.setAccessibleName('Adresse IP de la Wii')
        self.port = QSpinBox()
        self.port.setRange(1, 65535)
        self.port.setValue(int(self.settings.value('port', 35021)))
        self.port.setAccessibleName('Port de la Wii')
        self.code = QLineEdit()
        self.code.setPlaceholderText('Code à 6 chiffres')
        self.code.setMaxLength(6)
        self.code.setMaximumWidth(155)
        self.code.setAccessibleName('Code temporaire')
        self.connect_button = QPushButton('Se connecter')
        self.connect_button.setObjectName('primary')
        self.connect_button.clicked.connect(self.connect_wii)
        self.code.returnPressed.connect(self.connect_wii)
        for control in (self.host, self.port, self.code, self.connect_button):
            connect_layout.addWidget(control)
        outer.addWidget(connect_panel)
        middle = QHBoxLayout()
        sidebar, side = self.panel()
        sidebar.setFixedWidth(200)
        side.addWidget(self.label('EMPLACEMENTS', 'muted'))
        self.sd = QPushButton('▣   Carte SD')
        self.usb = QPushButton('▤   Périphérique USB')
        for button, path in ((self.sd, '/sd'), (self.usb, '/usb')):
            button.setObjectName('storage')
            button.setCheckable(True)
            button.clicked.connect(lambda checked=False, p=path: self.navigate(p))
            side.addWidget(button)
        side.addStretch()
        side.addWidget(self.label('MISES À JOUR', 'muted'))
        self.auto = QCheckBox('Automatiques')
        self.auto.setChecked(self.settings.value('auto_update', True, type=bool))
        self.auto.toggled.connect(lambda value: self.settings.setValue('auto_update', value))
        side.addWidget(self.auto)
        self.check_button = QPushButton('Vérifier maintenant')
        self.check_button.clicked.connect(lambda: self.check_updates(False))
        side.addWidget(self.check_button)
        self.pc_update = QPushButton('Mettre à jour le PC')
        self.pc_update.clicked.connect(self.update_pc)
        self.wii_update = QPushButton('Mettre à jour la Wii')
        self.wii_update.clicked.connect(self.update_wii)
        side.addWidget(self.pc_update)
        side.addWidget(self.wii_update)
        self.version_label = self.label(f'PC {__version__}', 'muted')
        side.addWidget(self.version_label)
        middle.addWidget(sidebar)
        explorer, body = self.panel()
        nav = QHBoxLayout()
        self.up = QPushButton('↑')
        self.up.setAccessibleName('Dossier parent')
        self.up.clicked.connect(lambda: self.navigate(str(PurePosixPath(self.remote).parent)))
        self.refresh = QPushButton('↻')
        self.refresh.setAccessibleName('Actualiser')
        self.refresh.clicked.connect(self.refresh_files)
        self.breadcrumb = QLabel('Carte SD')
        nav.addWidget(self.up)
        nav.addWidget(self.refresh)
        nav.addWidget(self.breadcrumb, 1)
        body.addLayout(nav)
        toolbar = QHBoxLayout()
        self.actions = []
        for text, callback in [('↑ Envoyer', self.choose_upload), ('↓ Récupérer', self.choose_download),
                               ('+ Dossier', self.new_folder), ('Renommer', self.rename_item), ('Supprimer', self.delete_items)]:
            button = QPushButton(text)
            button.clicked.connect(callback)
            toolbar.addWidget(button)
            self.actions.append(button)
        body.addLayout(toolbar)
        self.table = FileTable()
        self.table.cellDoubleClicked.connect(self.open_item)
        self.table.files_dropped.connect(self.upload_files)
        body.addWidget(self.table, 1)
        self.hint = self.label('Connecte-toi, puis dépose tes fichiers dans cette fenêtre.', 'muted')
        self.hint.setWordWrap(True)
        body.addWidget(self.hint)
        middle.addWidget(explorer, 1)
        outer.addLayout(middle, 1)
        transfer, layout = self.panel()
        row = QHBoxLayout()
        self.transfer_label = QLabel('Prêt pour les transferts locaux')
        self.speed = QLabel('')
        self.cancel = QPushButton('Annuler')
        self.cancel.clicked.connect(self.cancel_transfer)
        self.cancel.hide()
        row.addWidget(self.transfer_label, 1)
        row.addWidget(self.speed)
        row.addWidget(self.cancel)
        layout.addLayout(row)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setValue(0)
        self.bar.setTextVisible(False)
        layout.addWidget(self.bar)
        outer.addWidget(transfer)
        footer = QHBoxLayout()
        footer.addWidget(self.label('Réseau local • SD et USB • Aucun accès NAND', 'muted'))
        footer.addStretch()
        self.glass_label = self.label('', 'muted')
        footer.addWidget(self.glass_label)
        outer.addLayout(footer)

    @staticmethod
    def label(text, name):
        label = QLabel(text)
        label.setObjectName(name)
        return label

    @staticmethod
    def panel(horizontal=False):
        frame = QFrame()
        frame.setObjectName('panel')
        layout = QHBoxLayout(frame) if horizontal else QVBoxLayout(frame)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        return frame, layout

    def native_glass(self):
        self.glass_label.setText('Rendu hors écran' if QApplication.platformName() in ('offscreen', 'minimal') else enable_backdrop(self))
        if QApplication.platformName() in ('offscreen', 'minimal'):
            return
        self.animation = QPropertyAnimation(self, b'windowOpacity', self)
        self.animation.setDuration(300)
        self.animation.setStartValue(.1)
        self.animation.setEndValue(1.)
        self.animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.animation.start()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        gradient = QLinearGradient(0, 0, self.width(), self.height())
        gradient.setColorAt(0, QColor(234, 248, 255, 170))
        gradient.setColorAt(.55, QColor(235, 246, 255, 120))
        gradient.setColorAt(1, QColor(168, 218, 249, 160))
        painter.setBrush(gradient)
        painter.setPen(QColor(255, 255, 255, 220))
        painter.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 25, 25)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and event.position().y() < 100:
            if self.windowHandle() and self.windowHandle().startSystemMove():
                return
            self._drag_offset = event.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, event):
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)

    def mouseReleaseEvent(self, event):
        self._drag_offset = None

    def dragEnterEvent(self, event):
        if self.connected and not self.busy and event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        if self.connected and not self.busy:
            self.upload_files([Path(u.toLocalFile()) for u in event.mimeData().urls() if u.isLocalFile()])
            event.acceptProposedAction()

    def set_controls(self):
        active = self.connected and not self.busy
        for control in [self.table, self.sd, self.usb, self.up, self.refresh, *self.actions]:
            control.setEnabled(active)
        self.sd.setChecked(self.remote.startswith('/sd'))
        self.usb.setChecked(self.remote.startswith('/usb'))
        self.connect_button.setEnabled(not self.busy)
        for control in (self.host, self.port, self.code):
            control.setEnabled(not self.busy and not self.connected)
        self.check_button.setEnabled(not self.busy)
        newer_pc = bool(self.release and updates.version_tuple(self.release.version) > updates.version_tuple(__version__))
        newer_wii = bool(self.release and self.wii_version and updates.version_tuple(self.release.version) > updates.version_tuple(self.wii_version))
        self.pc_update.setEnabled(not self.busy and newer_pc)
        self.wii_update.setEnabled(active and newer_wii)
        self.connect_button.setText('Déconnecter' if self.connected else 'Se connecter')
        self.status.setText(('●  Wii connectée' if self.list_ready else '●  Wii connectée • stockage non chargé') if self.connected else '○  Hors connexion')

    def submit(self, kind, *args):
        if self.busy:
            return
        self.busy = True
        self.current_job = kind
        if kind == 'list':
            self.list_ready = False
        if kind == 'heartbeat':
            # Preserve the transfer messages while checking the existing socket.
            self.set_controls()
            self.request.emit((kind, args))
            return
        self.transfer_label.setText({'connect': 'Connexion à la Wii…', 'list': 'Lecture du dossier…',
            'upload': 'Envoi des fichiers…', 'download': 'Récupération des fichiers…',
            'check': 'Recherche de mises à jour…', 'pc_update': 'Téléchargement de la version PC…',
            'wii_update': 'Mise à jour de la Wii…'}.get(kind, 'Opération en cours…'))
        self.bar.setValue(0)
        self.speed.clear()
        self.cancel.setVisible(kind in ('upload', 'download', 'wii_update'))
        self.set_controls()
        self.request.emit((kind, args))

    def connect_wii(self):
        if self.connected:
            self.worker.client.close()
            self.connected = False
            self.list_ready = False
            self.entries = []
            self.table.setRowCount(0)
            self.set_controls()
            return
        self.settings.setValue('host', self.host.text().strip())
        self.settings.setValue('port', self.port.value())
        self.submit('connect', self.host.text().strip(), self.port.value(), self.code.text().strip())

    def check_connection(self):
        if self.connected and not self.busy:
            self.submit('heartbeat')

    def refresh_files(self):
        if self.connected:
            self.submit('list', self.remote)

    def navigate(self, path):
        if self.busy or not self.connected:
            return
        self.remote = path
        self.refresh_files()

    def selected(self):
        return [self.entries[row.row()] for row in self.table.selectionModel().selectedRows()]

    def open_item(self, row, column):
        entry = self.entries[row]
        if entry.is_dir:
            self.navigate(str(PurePosixPath(self.remote) / entry.name))
        else:
            self.choose_download()

    def upload_files(self, files):
        if self.connected and not self.busy and files:
            self.submit('upload', self.remote, files)

    def choose_upload(self):
        files, _ = QFileDialog.getOpenFileNames(self, 'Fichiers à envoyer')
        self.upload_files([Path(p) for p in files])

    def choose_download(self):
        entries = self.selected()
        if not entries:
            return
        folder = QFileDialog.getExistingDirectory(self, 'Dossier de destination')
        if folder:
            self.submit('download', Path(folder), self.remote, entries)

    def name_dialog(self, title, initial=''):
        text, ok = QInputDialog.getText(self, title, 'Nom :', text=initial)
        if ok and text:
            if text in ('.', '..') or any(c in text for c in '/\\:\0') or any(ord(c) < 32 for c in text):
                QMessageBox.warning(self, 'Nom invalide', 'Utilise un nom sans séparateurs de chemin.')
                return None
            return str(PurePosixPath(self.remote) / text)
        return None

    def new_folder(self):
        if path := self.name_dialog('Nouveau dossier'):
            self.submit('mkdir', path)

    def rename_item(self):
        entries = self.selected()
        if len(entries) == 1:
            old = str(PurePosixPath(self.remote) / entries[0].name)
            if new := self.name_dialog('Renommer', entries[0].name):
                if old != new:
                    self.submit('rename', old, new)

    def delete_items(self):
        entries = self.selected()
        if entries and QMessageBox.question(self, 'Supprimer',
                f'Supprimer définitivement {len(entries)} élément(s) sur la Wii ?\nLes dossiers doivent être vides.') == QMessageBox.StandardButton.Yes:
            self.submit('delete', *(str(PurePosixPath(self.remote) / e.name) for e in entries))

    def cancel_transfer(self):
        self.worker.cancel_event.set()
        self.worker.client.abort()
        self.transfer_label.setText('Annulation du transfert…')

    @Slot(object, object, float)
    def progress(self, done, total, speed):
        self.bar.setValue(round(done / total * 1000) if total else 1000)
        self.speed.setText(f'{size_text(done)} / {size_text(total)} • {size_text(speed)}/s')

    @Slot(object)
    def completed(self, value):
        kind, result = value
        self.busy = False
        if kind == 'heartbeat':
            self.set_controls()
            return
        self.cancel.hide()
        self.transfer_label.setText('Opération terminée')
        if kind == 'connect':
            self.connected = True
            self.wii_version = result
            self.version_label.setText(f'PC {__version__} • Wii {result}')
            self.code.clear()
            self.refresh_files()
            self.pending_auto = True
        elif kind == 'list':
            self.list_ready = True
            self.entries = result
            self.table.setRowCount(len(result))
            style = self.style()
            from PySide6.QtWidgets import QStyle
            for row, entry in enumerate(result):
                name = QTableWidgetItem(entry.name)
                name.setIcon(style.standardIcon(QStyle.StandardPixmap.SP_DirIcon if entry.is_dir else QStyle.StandardPixmap.SP_FileIcon))
                self.table.setItem(row, 0, name)
                self.table.setItem(row, 1, QTableWidgetItem('—' if entry.is_dir else size_text(entry.size)))
                try:
                    date = datetime.fromtimestamp(entry.modified).strftime('%d/%m/%Y %H:%M') if entry.modified else '—'
                except (OSError, ValueError, OverflowError):
                    date = '—'
                self.table.setItem(row, 2, QTableWidgetItem(date))
                self.table.setRowHeight(row, 44)
            self.breadcrumb.setText(self.remote.replace('/sd', 'Carte SD', 1).replace('/usb', 'USB', 1))
            self.transfer_label.setText(f'{len(result)} élément(s) affiché(s)' if result else 'Dossier vide')
            self.hint.setText(f'{len(result)} élément(s) • Glisse des fichiers ici pour les envoyer.' if result else 'Ce dossier est vide. Dépose un fichier ici pour l’envoyer.')
            if self.pending_auto:
                self.pending_auto = False
                QTimer.singleShot(100, self.run_automatic_updates)
        elif kind == 'check':
            self.release = result
            self.transfer_label.setText(f'Dernière version : {result.version}' if result else 'Aucune version publiée pour le moment')
            if self.auto.isChecked():
                QTimer.singleShot(200, self.run_automatic_updates)
        elif kind == 'pc_update':
            try:
                updates.launch_helper(result)
                self._updating = True
                self.close()
            except OSError as error:
                QMessageBox.warning(self, 'Mise à jour PC', str(error))
        elif kind == 'wii_update':
            self.wii_version = result
            self.transfer_label.setText('Wii mise à jour. Quitte puis relance HN Connect sur la Wii. A pour valider, B pour restaurer.')
            self.version_label.setText(f'PC {__version__} • Wii {result} installée')
            QTimer.singleShot(500, self.run_automatic_updates)
        else:
            self.refresh_files()
        self.set_controls()

    @Slot(str, bool)
    def failed(self, message, disconnected):
        self.busy = False
        self.cancel.hide()
        if disconnected:
            self.connected = False
            self.list_ready = False
            self.entries = []
            self.table.setRowCount(0)
        elif self.current_job == 'list':
            self.list_ready = False
        self.transfer_label.setText(message)
        self.set_controls()
        # Inline errors keep automatic checks quiet and never block transfers with modal popups.
        self.hint.setText(message)

    def check_updates(self, automatic):
        if self.busy:
            return
        if automatic and not self.auto.isChecked():
            return
        self.last_check = time.monotonic()
        self.submit('check')

    def run_automatic_updates(self):
        if self.busy or not self.auto.isChecked():
            return
        if not self.release:
            if time.monotonic() - self.last_check > 60:
                self.check_updates(True)
            return
        if self.connected and updates.version_tuple(self.release.version) > updates.version_tuple(self.wii_version):
            self.update_wii()
        elif getattr(sys, 'frozen', False) and updates.version_tuple(self.release.version) > updates.version_tuple(__version__):
            self.update_pc()

    def update_pc(self):
        if self.release:
            try:
                if not getattr(sys, 'frozen', False):
                    self.transfer_label.setText('Mode source : git pull puis relancer HN Connect')
                    return
                self.submit('pc_update', self.release.pc_asset())
            except KeyError:
                self.transfer_label.setText('Paquet PC indisponible pour cette plateforme')

    def update_wii(self):
        if self.release and self.connected:
            try:
                self.submit('wii_update', self.release.wii_asset(), self.release.version)
            except KeyError:
                self.transfer_label.setText('Paquet Wii indisponible dans cette version')

    def closeEvent(self, event: QCloseEvent):
        if self.busy and not getattr(self, '_updating', False):
            self.transfer_label.setText('Attends la fin de l’opération ou annule le transfert avant de quitter.')
            event.ignore()
            return
        self.worker.client.close()
        self.thread.quit()
        self.thread.wait(3000)
        event.accept()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName('HN Connect')
    app.setOrganizationName('Heivoli Network')
    app.setApplicationVersion(__version__)
    window = GlassWindow()
    window.show()
    return app.exec()
