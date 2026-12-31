"""
bobikA5
(formerly hacktiv8 / A5_Bypass_OSS)

An open-source research project focused on analyzing and experimenting with
the iOS activation process. See README.md and LICENSE for details.
"""

import asyncio
import sys

from PyQt5.QtWidgets import (
    QApplication, QWidget, QDialog,
    QVBoxLayout, QHBoxLayout, QFormLayout,
    QPushButton, QLabel, QMessageBox,
    QSpinBox, QCheckBox, QDialogButtonBox, QGraphicsDropShadowEffect
)
from PyQt5.QtCore import QSettings, Qt, QThread, pyqtSignal, QTimer, QPoint, QSize
from PyQt5.QtGui import QIcon, QPixmap, QColor

from pymobiledevice3.lockdown import create_using_usbmux

from exploits import get_exploit
from exploits.common import parse_version, resource_path
from exploits.itunesstored.itunesstored import (
    DEFAULT_ATTEMPTS, ItunesstoredExploit
)

APP_NAME = 'bobikA5'
APP_VERSION = '1.3.1'

ACCENT = '#2980E3'
ACCENT_DARK = '#185AAA'
BG = '#15181E'
PANEL = '#1D2129'
TEXT = '#E7EBF2'
SUBTEXT = '#8A93A3'

STYLESHEET = f"""
QWidget#panel {{
    background-color: {PANEL};
    border-radius: 14px;
}}
QWidget#titleBar {{
    background-color: transparent;
}}
QLabel#titleLabel {{
    color: {TEXT};
    font-size: 13px;
    font-weight: 600;
    letter-spacing: 1px;
}}
QLabel#statusLabel {{
    color: {TEXT};
    font-size: 14px;
}}
QLabel#subLabel {{
    color: {SUBTEXT};
    font-size: 11px;
}}
QPushButton#activateBtn {{
    background-color: {ACCENT};
    color: white;
    border: none;
    border-radius: 10px;
    padding: 10px 18px;
    font-size: 13px;
    font-weight: 600;
}}
QPushButton#activateBtn:hover {{
    background-color: {ACCENT_DARK};
}}
QPushButton#activateBtn:disabled {{
    background-color: #3A3F4B;
    color: #767C8A;
}}
QPushButton#iconBtn {{
    background-color: #2A2F3A;
    color: {TEXT};
    border: none;
    border-radius: 10px;
    font-size: 15px;
}}
QPushButton#iconBtn:hover {{
    background-color: #353B48;
}}
QPushButton#closeBtn {{
    background-color: transparent;
    color: {SUBTEXT};
    border: none;
    border-radius: 6px;
    font-size: 13px;
}}
QPushButton#closeBtn:hover {{
    background-color: #E53E3E;
    color: white;
}}
QDialog {{
    background-color: {PANEL};
    color: {TEXT};
}}
QLabel {{
    color: {TEXT};
}}
QSpinBox, QCheckBox {{
    color: {TEXT};
}}
QDialogButtonBox QPushButton {{
    background-color: {ACCENT};
    color: white;
    border: none;
    border-radius: 8px;
    padding: 6px 14px;
}}
QDialogButtonBox QPushButton:hover {{
    background-color: {ACCENT_DARK};
}}
"""


def load_settings():
    settings = QSettings()
    return {
        'attempts': settings.value('attempts', DEFAULT_ATTEMPTS, int),
        'template': settings.value('template', True, bool),
    }


def save_settings(settings):
    out = QSettings()
    out.setValue('attempts', settings['attempts'])
    out.setValue('template', settings['template'])


class SettingsDialog(QDialog):
    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Settings')

        self.attempts = QSpinBox()
        self.attempts.setRange(1, 99)
        self.attempts.setValue(settings['attempts'])

        self.template = QCheckBox()
        self.template.setChecked(settings['template'])

        layout = QFormLayout(self)
        layout.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        layout.addRow(QLabel('<b>itunesstored</b>'))
        layout.addRow('Attempts:', self.attempts)
        layout.addRow('Use MobileGestalt cache template:', self.template)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

        credit = QLabel('original code by hacktiv8')
        credit.setObjectName('subLabel')
        credit.setAlignment(Qt.AlignCenter)
        layout.addRow(credit)

    def values(self):
        return {
            'attempts': self.attempts.value(),
            'template': self.template.isChecked(),
        }


class ActivationThread(QThread):
    status = pyqtSignal(str)
    success = pyqtSignal(str)
    error = pyqtSignal(str)

    def __init__(self, settings):
        super().__init__()
        self.settings = settings

    def run(self):
        try:
            asyncio.run(self.activate())
        except TimeoutError:
            self.error.emit(
                'Device did not reconnect in time. Please ensure it is connected and try again.'
            )
        except Exception as e:
            self.error.emit(repr(e))

    async def activate(self):
        lockdown = await create_using_usbmux()
        try:
            values = await lockdown.get_value()

            if values.get('ActivationState') == 'Activated':
                self.success.emit('Device is already activated')
                return

            exploit_cls = await get_exploit(
                parse_version(values.get('ProductVersion')), lockdown.udid
            )
            if exploit_cls is None:
                self.error.emit('Unsupported iOS version')
                return

            self.status.emit('Activating device...')
            await exploit_cls(log=self.status.emit, **self.settings).run(lockdown)
            self.success.emit('Done!')
        finally:
            await lockdown.close()


class TitleBar(QWidget):
    """Custom flat title bar for the frameless window."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName('titleBar')
        self._win = parent
        self._drag_pos = None
        self.setFixedHeight(34)

        self.title = QLabel(APP_NAME.upper())
        self.title.setObjectName('titleLabel')

        self.close_btn = QPushButton('\u2715')
        self.close_btn.setObjectName('closeBtn')
        self.close_btn.setFixedSize(26, 26)
        self.close_btn.clicked.connect(self._win.close)

        self.min_btn = QPushButton('\u2013')
        self.min_btn.setObjectName('closeBtn')
        self.min_btn.setFixedSize(26, 26)
        self.min_btn.clicked.connect(self._win.showMinimized)

        row = QHBoxLayout(self)
        row.setContentsMargins(14, 4, 8, 4)
        row.addWidget(self.title)
        row.addStretch()
        row.addWidget(self.min_btn)
        row.addWidget(self.close_btn)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPos() - self._win.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.LeftButton and self._drag_pos is not None:
            self._win.move(event.globalPos() - self._drag_pos)
            event.accept()


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()

        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(460, 360)
        self.setWindowIcon(QIcon(resource_path('assets/icon.ico')))

        self.version = (0,)
        self.settings = load_settings()

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        panel = QWidget()
        panel.setObjectName('panel')
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(28)
        shadow.setOffset(0, 6)
        shadow.setColor(QColor(0, 0, 0, 160))
        panel.setGraphicsEffect(shadow)

        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(0, 0, 0, 20)
        panel_layout.setSpacing(0)

        panel_layout.addWidget(TitleBar(self))

        banner = QLabel()
        pix = QPixmap(resource_path('assets/banner.png'))
        banner.setPixmap(pix.scaledToHeight(120, Qt.SmoothTransformation))
        banner.setAlignment(Qt.AlignCenter)
        banner.setContentsMargins(0, 6, 0, 10)
        panel_layout.addWidget(banner)

        self.status = QLabel('No device connected')
        self.status.setObjectName('statusLabel')
        self.status.setAlignment(Qt.AlignCenter)

        self.sub = QLabel('Connect a device over USB to begin')
        self.sub.setObjectName('subLabel')
        self.sub.setAlignment(Qt.AlignCenter)

        panel_layout.addWidget(self.status)
        panel_layout.addWidget(self.sub)
        panel_layout.addSpacing(16)

        self.activate = QPushButton('Activate Device')
        self.activate.setObjectName('activateBtn')
        self.activate.setFixedHeight(42)
        self.activate.setEnabled(False)

        self.settings_btn = QPushButton('\u2699')
        self.settings_btn.setObjectName('iconBtn')
        self.settings_btn.setFixedSize(42, 42)
        self.settings_btn.setToolTip('Settings')
        self.settings_btn.clicked.connect(self.open_settings)

        row = QHBoxLayout()
        row.setContentsMargins(24, 0, 24, 0)
        row.setSpacing(10)
        row.addWidget(self.activate)
        row.addWidget(self.settings_btn)
        panel_layout.addLayout(row)

        outer.addWidget(panel)

        self.activate.clicked.connect(self.start_activation)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll_device)
        self.timer.start(1000)

    def poll_device(self):
        async def detect():
            lockdown = await create_using_usbmux()
            try:
                values = await lockdown.get_value()

                product = values.get('ProductType')
                version = values.get('ProductVersion')
                build = values.get('BuildVersion')
                version_tuple = parse_version(version)
                exploit_cls = await get_exploit(version_tuple, lockdown.udid)
                return product, version, build, version_tuple, exploit_cls, lockdown.udid
            finally:
                await lockdown.close()

        try:
            product, version, build, version_tuple, exploit_cls, udid = asyncio.run(detect())
        except Exception:
            self._set_state('No device connected', 'Connect a device over USB to begin', False)
            return

        if exploit_cls is None:
            self._set_state(f'Unsupported {product} iOS version: {version}', '', False)
            return

        if not asyncio.run(exploit_cls.available(product, build, udid, **self.settings)):
            self._set_state(
                exploit_cls.unavailable.format(product=product, version=version), '', False
            )
            return

        self.version = version_tuple
        self._set_state(f'Connected: {product} ({version})', 'Ready to activate', True)

    def _set_state(self, text, sub_text, enabled):
        self.status.setText(text)
        self.sub.setText(sub_text)
        self.activate.setEnabled(enabled)

    def open_settings(self):
        dialog = SettingsDialog(self.settings, self)
        if dialog.exec_() == QDialog.Accepted:
            self.settings = dialog.values()
            save_settings(self.settings)

    def start_activation(self):
        QMessageBox.information(
            self,
            'Info',
            'Your device will now be activated. Your device will reboot during the process.'
        )

        self.timer.stop()
        self.activate.setEnabled(False)

        self.worker = ActivationThread(self.settings)
        self.worker.status.connect(lambda msg: self._set_state(msg, '', False))
        self.worker.success.connect(self.on_success)
        self.worker.error.connect(self.on_error)
        self.worker.start()

    def on_success(self, msg):
        self.status.setText(msg)
        QMessageBox.information(self, 'Success', msg)
        self.activate.setEnabled(True)
        self.timer.start(1000)

    def on_error(self, msg):
        QMessageBox.critical(self, 'Error', msg)
        self.status.setText('Error occurred')
        self.timer.start(1000)


if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setOrganizationName(APP_NAME)
    app.setApplicationName(APP_NAME)
    app.setStyleSheet(STYLESHEET)

    window = MainWindow()
    window.show()
    sys.exit(app.exec())
