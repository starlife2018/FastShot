import sys
import os
import ctypes
from ctypes.wintypes import MSG

# Ensure parent directory is in sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PyQt6.QtCore import (Qt, QRect, QPoint, pyqtSignal, QTimer, QCoreApplication, 
                         QAbstractNativeEventFilter, QObject, QSize)
from PyQt6.QtGui import QIcon, QPixmap, QGuiApplication, QAction, QPainter
from PyQt6.QtWidgets import (QApplication, QSystemTrayIcon, QMenu, QMessageBox, 
                             QDialog, QVBoxLayout, QLabel, QPushButton, QHBoxLayout)

from src import icons
from src.overlay import OverlayWindow

# Windows API Constants for Global Hotkeys
WM_HOTKEY = 0x0312
MOD_NOREPEAT = 0x4000
MOD_CONTROL = 0x0002
VK_SNAPSHOT = 0x2C  # PrintScreen key

class NativeHotkeyFilter(QAbstractNativeEventFilter):
    def __init__(self, callback):
        super().__init__()
        self.callback = callback

    def nativeEventFilter(self, event_type, message):
        if event_type == b"windows_generic_MSG":
            msg = MSG.from_address(message.__int__())
            if msg.message == WM_HOTKEY:
                self.callback()
                return True, 0  # Event handled
        return False, 0


import winreg

APP_NAME = "FastShot"

def set_autorun(enable: bool):
    key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE)
        if enable:
            exe_path = sys.executable if getattr(sys, 'frozen', False) else os.path.abspath(sys.argv[0])
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, f'"{exe_path}"')
        else:
            try:
                winreg.DeleteValue(key, APP_NAME)
            except FileNotFoundError:
                pass
        winreg.CloseKey(key)
    except Exception as e:
        print(f"Autorun error: {e}")

def is_autorun_enabled() -> bool:
    key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_READ)
        value, _ = winreg.QueryValueEx(key, APP_NAME)
        winreg.CloseKey(key)
        return True
    except FileNotFoundError:
        return False


class AboutDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("О программе FastShot")
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)
        self.setFixedSize(320, 240)
        self.init_ui()

    def init_ui(self):
        self.setStyleSheet("""
            QDialog {
                background-color: #1e1e24;
                color: #ffffff;
            }
            QLabel {
                color: #ffffff;
                font-family: "Segoe UI";
            }
            QPushButton {
                background-color: #7c3aed;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 6px 16px;
                font-weight: bold;
                font-family: "Segoe UI";
            }
            QPushButton:hover {
                background-color: #8b5cf6;
            }
            QPushButton:pressed {
                background-color: #6d28d9;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        # App Icon
        icon_label = QLabel(self)
        app_pix = icons.get_pixmap_from_base64(64)
        icon_label.setPixmap(app_pix)
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(icon_label)

        # Title
        title_label = QLabel("FastShot", self)
        title_label.setStyleSheet("font-size: 18px; font-weight: bold; color: #a855f7;")
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title_label)

        # Description
        desc_label = QLabel(
            "Программа для быстрого создания скриншотов.\n"
            "Версия 1.0.0\n\n"
            "Автор: Костенко Александр.\n\n"
            "Используйте клавишу PrintScreen для запуска.",
            self
        )
        desc_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        desc_label.setStyleSheet("font-size: 11px; color: #cbd5e1;")
        layout.addWidget(desc_label)

        # Button Layout
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        ok_btn = QPushButton("Закрыть", self)
        ok_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        ok_btn.clicked.connect(self.accept)
        btn_layout.addWidget(ok_btn)
        btn_layout.addStretch()
        
        layout.addLayout(btn_layout)


class FastShotApp(QObject):
    def __init__(self, app: QApplication):
        super().__init__()
        self.app = app
        self.overlay_window = None
        self.hotkeys_registered = False

        # Init system tray
        self.init_tray()
        
        # Register Hotkeys
        self.register_global_hotkeys()

        # Install Native Event Filter to intercept hotkeys
        self.hotkey_filter = NativeHotkeyFilter(self.trigger_screenshot)
        QCoreApplication.eventDispatcher().installNativeEventFilter(self.hotkey_filter)

    def init_tray(self):
        # Create tray icon
        self.tray_icon = QSystemTrayIcon(self)
        
        # Load app logo from base64 for tray
        tray_pix = icons.get_pixmap_from_base64(24)
        self.tray_icon.setIcon(QIcon(tray_pix))
        self.tray_icon.setToolTip("FastShot (Аналог LightShot)")

        # Create tray context menu
        self.tray_menu = QMenu()
        self.tray_menu.setStyleSheet("""
            QMenu {
                background-color: #1e1e24;
                color: #ffffff;
                border: 1px solid rgba(255, 255, 255, 0.1);
                padding: 4px;
            }
            QMenu::item {
                padding: 6px 20px 6px 12px;
                border-radius: 4px;
            }
            QMenu::item:selected {
                background-color: #7c3aed;
                color: #ffffff;
            }
            QMenu::separator {
                height: 1px;
                background-color: rgba(255, 255, 255, 0.1);
                margin: 4px 0px;
            }
        """)

        # Menu Actions
        take_action = QAction("Сделать скриншот", self)
        take_action.triggered.connect(lambda: self.trigger_screenshot(delay=180)) # Allow menu time to hide
        self.tray_menu.addAction(take_action)

        self.tray_menu.addSeparator()

        self.tray_menu.addSeparator()

        self.autorun_action = QAction("Автозапуск при старте Windows", self)
        self.autorun_action.setCheckable(True)
        self.autorun_action.setChecked(is_autorun_enabled())
        self.autorun_action.toggled.connect(self.toggle_autorun)
        self.tray_menu.addAction(self.autorun_action)

        about_action = QAction("О программе...", self)
        about_action.triggered.connect(self.show_about)
        self.tray_menu.addAction(about_action)

        exit_action = QAction("Выход", self)
        exit_action.triggered.connect(self.quit_app)
        self.tray_menu.addAction(exit_action)

        self.tray_icon.setContextMenu(self.tray_menu)
        self.tray_icon.show()

        # Handle double click on tray icon to take screenshot
        self.tray_icon.activated.connect(self.on_tray_activated)

    def toggle_autorun(self, checked):
        set_autorun(checked)

    def on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger: # Left click
            # Show screenshot overlay with a slight delay
            self.trigger_screenshot(delay=180)

    def register_global_hotkeys(self):
        if self.hotkeys_registered:
            return
            
        # 1. PrintScreen key
        r1 = ctypes.windll.user32.RegisterHotKey(None, 1, MOD_NOREPEAT, VK_SNAPSHOT)
        # 2. Ctrl + PrintScreen as a fallback/alternative
        r2 = ctypes.windll.user32.RegisterHotKey(None, 2, MOD_CONTROL | MOD_NOREPEAT, VK_SNAPSHOT)
        
        self.hotkeys_registered = r1 or r2

    def unregister_global_hotkeys(self):
        if not self.hotkeys_registered:
            return
        ctypes.windll.user32.UnregisterHotKey(None, 1)
        ctypes.windll.user32.UnregisterHotKey(None, 2)
        self.hotkeys_registered = False

    def trigger_screenshot(self, delay=0):
        if self.overlay_window is not None:
            # Screenshot is already active
            return

        if delay > 0:
            QTimer.singleShot(delay, self._capture_and_show)
        else:
            self._capture_and_show()

    def _capture_and_show(self):
        # Prevent capturing if overlay is active
        if self.overlay_window is not None:
            return

        # Unregister hotkeys temporarily so printscreen works clean if needed or doesn't re-trigger
        self.unregister_global_hotkeys()

        # Stitch all screen images
        screens = QGuiApplication.screens()
        if not screens:
            self.register_global_hotkeys()
            return

        # Multi-monitor virtual geometry calculations
        left = min(s.geometry().left() for s in screens)
        top = min(s.geometry().top() for s in screens)
        right = max(s.geometry().right() for s in screens)
        bottom = max(s.geometry().bottom() for s in screens)

        virtual_rect = QRect(left, top, right - left, bottom - top)

        # Draw all screens onto a single large virtual QPixmap
        full_pixmap = QPixmap(virtual_rect.size())
        full_pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(full_pixmap)
        for s in screens:
            screen_pix = s.grabWindow(0)
            screen_pos = s.geometry().topLeft() - virtual_rect.topLeft()
            painter.drawPixmap(screen_pos, screen_pix)
        painter.end()

        # Create overlay window
        self.overlay_window = OverlayWindow(full_pixmap, virtual_rect)
        self.overlay_window.closed.connect(self.on_overlay_closed)
        self.overlay_window.show()
        self.overlay_window.activateWindow()

    def on_overlay_closed(self):
        if self.overlay_window:
            self.overlay_window.deleteLater()
        self.overlay_window = None
        # Re-register hotkeys when selection overlay exits
        self.register_global_hotkeys()
    def show_about(self):
        dialog = AboutDialog()
        dialog.exec()

    def quit_app(self):
        self.unregister_global_hotkeys()
        self.tray_icon.hide()
        self.app.quit()


def check_single_instance() -> bool:
    # Single instance lock using PyQt's QLocalServer
    from PyQt6.QtNetwork import QLocalServer, QLocalSocket
    
    server_name = "FastShot_SingleInstance_Mutex_Server"
    
    # Try connecting to existing server
    socket = QLocalSocket()
    socket.connectToServer(server_name)
    if socket.waitForConnected(300):
        # Server exists, notify it to open screenshot
        socket.write(b"trigger_screenshot")
        socket.waitForBytesWritten(1000)
        socket.disconnectFromServer()
        return False  # Already running
        
    # No server, start one
    # Cleanup previous instances' socket files on disk if necessary
    QLocalServer.removeServer(server_name)
    global_server = QLocalServer()
    if global_server.listen(server_name):
        # Expose global server to keep it alive
        QCoreApplication.instance()._single_instance_server = global_server
        
        # Connect new connections to trigger screenshot
        def handle_new_connection():
            client_socket = global_server.nextPendingConnection()
            if client_socket.waitForReadyRead(500):
                msg = client_socket.readAll().data()
                if msg == b"trigger_screenshot":
                    app_obj = QCoreApplication.instance()._app_controller
                    if app_obj:
                        # Call trigger screenshot in main thread
                        QTimer.singleShot(0, lambda: app_obj.trigger_screenshot())
            client_socket.disconnectFromServer()
            
        global_server.newConnection.connect(handle_new_connection)
        return True
    return True


def main():
    # Force high DPI scaling support
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    # 1. Single Instance Check
    if not check_single_instance():
        print("FastShot is already running.")
        sys.exit(0)

    # 2. Start Application logic
    controller = FastShotApp(app)
    app._app_controller = controller

    # 3. Enter Event Loop
    code = app.exec()
    sys.exit(code)


if __name__ == "__main__":
    main()
