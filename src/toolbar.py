from enum import Enum
from PyQt6.QtCore import Qt, pyqtSignal, QSize
from PyQt6.QtGui import QColor, QIcon
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, 
                             QColorDialog, QFrame, QToolTip)
from src import icons

class ToolType(Enum):
    NONE = 0
    PEN = 1
    LINE = 2
    ARROW = 3
    RECT = 4
    MARKER = 5
    TEXT = 6
    BLUR = 7

class DrawingToolbar(QWidget):
    tool_changed = pyqtSignal(ToolType)
    color_changed = pyqtSignal(QColor)
    undo_requested = pyqtSignal()
    redo_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.active_tool = ToolType.NONE
        self.active_color = QColor("#ef4444")  # Default modern red
        self.init_ui()

    def init_ui(self):
        # Master layout
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(6)

        # Style the frame for glassmorphism look
        self.frame = QFrame(self)
        self.frame.setObjectName("ToolbarFrame")
        self.frame.setStyleSheet("""
            QFrame#ToolbarFrame {
                background-color: rgba(20, 20, 25, 0.9);
                border: 1px solid rgba(255, 255, 255, 0.15);
                border-radius: 8px;
            }
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 6px;
                padding: 6px;
                min-width: 24px;
                min-height: 24px;
            }
            QPushButton:hover {
                background-color: rgba(255, 255, 255, 0.12);
            }
            QPushButton:pressed {
                background-color: rgba(255, 255, 255, 0.2);
            }
        """)
        
        frame_layout = QVBoxLayout(self.frame)
        frame_layout.setContentsMargins(4, 4, 4, 4)
        frame_layout.setSpacing(6)

        # Tool buttons setup
        self.buttons = {}
        
        tool_configs = [
            (ToolType.PEN, icons.PEN, "Карандаш"),
            (ToolType.LINE, icons.LINE, "Линия"),
            (ToolType.ARROW, icons.ARROW, "Стрелка"),
            (ToolType.RECT, icons.RECTANGLE, "Прямоугольник"),
            (ToolType.MARKER, icons.MARKER, "Маркер"),
            (ToolType.BLUR, icons.BLUR, "Размытие (Blur)"),
            (ToolType.TEXT, icons.TEXT, "Текст"),
        ]

        for tool_type, svg_str, tooltip in tool_configs:
            btn = QPushButton(self.frame)
            btn.setIcon(icons.get_icon_from_svg(svg_str, "#ffffff"))
            btn.setIconSize(QSize(20, 20))
            btn.setToolTip(tooltip)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda checked, t=tool_type: self.select_tool(t))
            frame_layout.addWidget(btn)
            self.buttons[tool_type] = btn

        # Color picker button
        self.color_btn = QPushButton(self.frame)
        self.update_color_button_icon()
        self.color_btn.setToolTip("Выбрать цвет")
        self.color_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.color_btn.clicked.connect(self.choose_color)
        frame_layout.addWidget(self.color_btn)

        # Separator line
        sep = QFrame(self.frame)
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setFrameShadow(QFrame.Shadow.Sunken)
        sep.setStyleSheet("background-color: rgba(255, 255, 255, 0.1); max-height: 1px;")
        frame_layout.addWidget(sep)

        # History Layout (Undo/Redo)
        history_layout = QHBoxLayout()
        history_layout.setContentsMargins(0, 0, 0, 0)
        history_layout.setSpacing(2)

        self.undo_btn = QPushButton(self.frame)
        self.undo_btn.setIcon(icons.get_icon_from_svg(icons.UNDO, "#ffffff"))
        self.undo_btn.setIconSize(QSize(20, 20))
        self.undo_btn.setToolTip("Отменить (Ctrl+Z)")
        self.undo_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.undo_btn.clicked.connect(self.undo_requested.emit)
        history_layout.addWidget(self.undo_btn)

        self.redo_btn = QPushButton(self.frame)
        self.redo_btn.setIcon(icons.get_icon_from_svg(icons.REDO, "#ffffff"))
        self.redo_btn.setIconSize(QSize(20, 20))
        self.redo_btn.setToolTip("Повторить (Ctrl+Y)")
        self.redo_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.redo_btn.clicked.connect(self.redo_requested.emit)
        history_layout.addWidget(self.redo_btn)

        frame_layout.addLayout(history_layout)

        layout.addWidget(self.frame)
        self.adjustSize()

    def select_tool(self, tool_type: ToolType):
        if self.active_tool == tool_type:
            # Deselect tool if clicked again, set to none
            self.active_tool = ToolType.NONE
        else:
            self.active_tool = tool_type

        # Update button styling
        for t_type, btn in self.buttons.items():
            if t_type == self.active_tool:
                btn.setStyleSheet("""
                    QPushButton {
                        background-color: rgba(124, 58, 237, 0.85); /* Electric Violet */
                        border: 1px solid rgba(168, 85, 247, 0.6);
                    }
                    QPushButton:hover {
                        background-color: rgba(139, 92, 246, 0.9);
                    }
                """)
            else:
                btn.setStyleSheet("")
                
        self.tool_changed.emit(self.active_tool)

    def choose_color(self):
        # Open QColorDialog
        color = QColorDialog.getColor(self.active_color, self, "Выберите цвет рисования")
        if color.isValid():
            self.active_color = color
            self.update_color_button_icon()
            self.color_changed.emit(self.active_color)

    def update_color_button_icon(self):
        self.color_btn.setIcon(icons.get_icon_from_svg(icons.COLOR, self.active_color.name()))
        self.color_btn.setIconSize(QSize(20, 20))


class ActionToolbar(QWidget):
    copy_requested = pyqtSignal()
    save_requested = pyqtSignal()
    print_requested = pyqtSignal()
    close_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()

    def init_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(6)

        self.frame = QFrame(self)
        self.frame.setObjectName("ActionFrame")
        self.frame.setStyleSheet("""
            QFrame#ActionFrame {
                background-color: rgba(20, 20, 25, 0.9);
                border: 1px solid rgba(255, 255, 255, 0.15);
                border-radius: 8px;
            }
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 6px;
                padding: 6px;
                min-width: 24px;
                min-height: 24px;
            }
            QPushButton:hover {
                background-color: rgba(255, 255, 255, 0.12);
            }
            QPushButton:pressed {
                background-color: rgba(255, 255, 255, 0.2);
            }
            QPushButton#CloseButton:hover {
                background-color: rgba(239, 68, 68, 0.8);
            }
        """)

        frame_layout = QHBoxLayout(self.frame)
        frame_layout.setContentsMargins(4, 4, 4, 4)
        frame_layout.setSpacing(6)

        # Action buttons configs
        actions = [
            (icons.COPY, "Копировать в буфер (Ctrl+C)", self.copy_requested.emit),
            (icons.SAVE, "Сохранить в файл (Ctrl+S)", self.save_requested.emit),
            (icons.PRINT, "Печать (Ctrl+P)", self.print_requested.emit),
        ]

        for svg_str, tooltip, slot in actions:
            btn = QPushButton(self.frame)
            btn.setIcon(icons.get_icon_from_svg(svg_str, "#ffffff"))
            btn.setIconSize(QSize(20, 20))
            btn.setToolTip(tooltip)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(slot)
            frame_layout.addWidget(btn)

        # Close button
        self.close_btn = QPushButton(self.frame)
        self.close_btn.setObjectName("CloseButton")
        self.close_btn.setIcon(icons.get_icon_from_svg(icons.CLOSE, "#ffffff"))
        self.close_btn.setIconSize(QSize(20, 20))
        self.close_btn.setToolTip("Закрыть (Esc)")
        self.close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_btn.clicked.connect(self.close_requested.emit)
        frame_layout.addWidget(self.close_btn)

        layout.addWidget(self.frame)
        self.adjustSize()
