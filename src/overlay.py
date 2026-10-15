from PyQt6.QtCore import Qt, QRect, QPoint, pyqtSignal, QSize, QDir, QFileInfo, QDateTime
from PyQt6.QtGui import (QIcon, QPixmap, QColor, QPainter, QPen, QFont, 
                         QGuiApplication, QKeySequence, QShortcut, QCursor)
from PyQt6.QtWidgets import (QWidget, QLineEdit, QFileDialog, QMessageBox, 
                             QApplication)
from PyQt6.QtPrintSupport import QPrinter, QPrintDialog

from src.toolbar import DrawingToolbar, ActionToolbar, ToolType
from src.canvas_items import (PenItem, MarkerItem, LineItem, ArrowItem, 
                              RectItem, TextItem, BlurItem)

class OverlayWindow(QWidget):
    closed = pyqtSignal()

    def __init__(self, original_pixmap: QPixmap, screen_geometry: QRect):
        super().__init__()
        self.original_pixmap = original_pixmap
        self.screen_geometry = screen_geometry

        # Window flags for transparent full-screen overlay
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint | 
            Qt.WindowType.WindowStaysOnTopHint | 
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, False)
        
        # Position the window to cover the entire virtual screen geometry (multi-monitor support)
        self.setGeometry(screen_geometry)

        # Selection state
        self.selected_rect = QRect()
        self.is_selecting = False
        self.is_selected = False
        
        # Resizing state
        self.dragging_handle = -1
        self.anchor_point = None
        self.resize_anchor_val = 0
        
        # Moving selection state
        self.is_moving_selection = False
        self.drag_start_offset = QPoint()

        # Drawing state
        self.current_tool = ToolType.NONE
        self.current_color = QColor("#ef4444")  # Default modern red
        self.drawings = []
        self.redo_stack = []
        self.active_drawing_item = None
        self.is_drawing = False

        # Text editing state
        self.text_editor = None
        self.text_editor_pos = QPoint()

        # Toolbars setup
        self.init_toolbars()

        # Configure cursor
        self.setCursor(Qt.CursorShape.CrossCursor)

        # Track directory for file dialog
        self.last_directory = ""

        # Setup shortcuts
        self.setup_shortcuts()

    def init_toolbars(self):
        # Create toolbars as child widgets
        self.drawing_tb = DrawingToolbar(self)
        self.action_tb = ActionToolbar(self)

        # Connect toolbar signals
        self.drawing_tb.tool_changed.connect(self.set_active_tool)
        self.drawing_tb.color_changed.connect(self.set_active_color)
        self.drawing_tb.undo_requested.connect(self.undo_last_draw)
        self.drawing_tb.redo_requested.connect(self.redo_last_draw)

        self.action_tb.copy_requested.connect(self.copy_to_clipboard)
        self.action_tb.save_requested.connect(self.save_to_file)
        self.action_tb.print_requested.connect(self.print_screenshot)
        self.action_tb.close_requested.connect(self.close)

        # Hide initially
        self.drawing_tb.hide()
        self.action_tb.hide()

    def setup_shortcuts(self):
        # Keyboard shortcuts
        QShortcut(QKeySequence("Esc"), self, self.close)
        QShortcut(QKeySequence("Ctrl+Z"), self, self.undo_last_draw)
        QShortcut(QKeySequence("Ctrl+Y"), self, self.redo_last_draw)
        QShortcut(QKeySequence("Ctrl+C"), self, self.copy_to_clipboard)
        QShortcut(QKeySequence("Ctrl+S"), self, self.save_to_file)
        QShortcut(QKeySequence("Ctrl+P"), self, self.print_screenshot)

    def set_active_tool(self, tool_type: ToolType):
        if self.text_editor:
            self.finish_text_editing()
        self.current_tool = tool_type
        self.update_cursor_shape(self.mapFromGlobal(QCursor.pos()))

    def set_active_color(self, color: QColor):
        self.current_color = color

    # Resizing Handles Calculation
    def get_handle_rects(self) -> list[QRect]:
        r = self.selected_rect
        if not r.isValid() or r.isEmpty():
            return []
        
        hs = 8  # Handle width/height
        half = hs // 2
        
        left = r.left()
        right = r.right()
        top = r.top()
        bottom = r.bottom()
        cx = r.center().x()
        cy = r.center().y()
        
        points = [
            QPoint(left, top),      # 0: Top-Left
            QPoint(cx, top),        # 1: Top-Middle
            QPoint(right, top),     # 2: Top-Right
            QPoint(right, cy),      # 3: Middle-Right
            QPoint(right, bottom),  # 4: Bottom-Right
            QPoint(cx, bottom),     # 5: Bottom-Middle
            QPoint(left, bottom),   # 6: Bottom-Left
            QPoint(left, cy)        # 7: Middle-Left
        ]
        
        return [QRect(p.x() - half, p.y() - half, hs, hs) for p in points]

    def get_handle_at(self, pos: QPoint) -> int:
        rects = self.get_handle_rects()
        for idx, rect in enumerate(rects):
            # Expand hitbox slightly for touch/easier click
            detection_rect = rect.adjusted(-4, -4, 4, 4)
            if detection_rect.contains(pos):
                return idx
        return -1

    def update_cursor_shape(self, pos: QPoint):
        if not self.is_selected:
            self.setCursor(Qt.CursorShape.CrossCursor)
            return

        handle_idx = self.get_handle_at(pos)
        if handle_idx == 0 or handle_idx == 4:
            self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        elif handle_idx == 2 or handle_idx == 6:
            self.setCursor(Qt.CursorShape.SizeBDiagCursor)
        elif handle_idx == 1 or handle_idx == 5:
            self.setCursor(Qt.CursorShape.SizeVerCursor)
        elif handle_idx == 3 or handle_idx == 7:
            self.setCursor(Qt.CursorShape.SizeHorCursor)
        elif self.selected_rect.contains(pos):
            if self.current_tool == ToolType.NONE:
                self.setCursor(Qt.CursorShape.SizeAllCursor)
            else:
                self.setCursor(Qt.CursorShape.CrossCursor)
        else:
            self.setCursor(Qt.CursorShape.ArrowCursor)

    def position_toolbars(self):
        if not self.is_selected:
            self.drawing_tb.hide()
            self.action_tb.hide()
            return
        
        r = self.selected_rect
        v_w = self.drawing_tb.width()
        v_h = self.drawing_tb.height()
        h_w = self.action_tb.width()
        h_h = self.action_tb.height()
        
        margin = 8
        
        # 1. Position vertical toolbar (Drawing tools) - to the right of selection
        v_x = r.right() + margin
        v_y = r.top()
        
        # If it doesn't fit on the right, place it on the left
        if v_x + v_w > self.width():
            v_x = r.left() - v_w - margin
            
        # If selection is too wide and spans the whole screen, put it inside on the right
        if v_x < 0 or v_x + v_w > self.width():
            v_x = r.right() - v_w - margin
            v_y = r.top() + margin
            
        # Constrain vertically
        v_y = max(margin, min(v_y, self.height() - v_h - margin))
        
        # 2. Position horizontal toolbar (Actions) - below selection, right-aligned
        h_x = r.right() - h_w
        h_y = r.bottom() + margin
        
        # If it doesn't fit below, place it above
        if h_y + h_h > self.height():
            h_y = r.top() - h_h - margin
            
        # If selection spans the whole screen vertically, place it inside on the bottom
        if h_y < 0 or h_y + h_h > self.height():
            h_y = r.bottom() - h_h - margin
            h_x = r.right() - h_w - margin
            
        # Constrain horizontally
        h_x = max(margin, min(h_x, self.width() - h_w - margin))
        
        self.drawing_tb.move(int(v_x), int(v_y))
        self.action_tb.move(int(h_x), int(h_y))
        
        self.drawing_tb.show()
        self.action_tb.show()

    # Mouse Events
    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return

        pos = event.position().toPoint()

        # Handle text editing focus finish when clicking elsewhere
        if self.text_editor and not self.text_editor.geometry().contains(pos):
            self.finish_text_editing()
            # Re-fetch cursor position in case editing finish updates overlay layout
            pos = event.position().toPoint()

        # Resizing mode check
        handle_idx = self.get_handle_at(pos)
        if handle_idx != -1:
            self.dragging_handle = handle_idx
            r = self.selected_rect
            # Establish anchor point based on handle index
            if handle_idx == 0:  # TL
                self.anchor_point = QPoint(r.right(), r.bottom())
            elif handle_idx == 1:  # TM
                self.resize_anchor_val = r.bottom()
            elif handle_idx == 2:  # TR
                self.anchor_point = QPoint(r.left(), r.bottom())
            elif handle_idx == 3:  # MR
                self.resize_anchor_val = r.left()
            elif handle_idx == 4:  # BR
                self.anchor_point = QPoint(r.left(), r.top())
            elif handle_idx == 5:  # BM
                self.resize_anchor_val = r.top()
            elif handle_idx == 6:  # BL
                self.anchor_point = QPoint(r.right(), r.top())
            elif handle_idx == 7:  # ML
                self.resize_anchor_val = r.right()
            return

        # Moving selection check
        if self.is_selected and self.selected_rect.contains(pos) and self.current_tool == ToolType.NONE:
            self.is_moving_selection = True
            self.drag_start_offset = pos - self.selected_rect.topLeft()
            return

        # Drawing Mode check
        if self.is_selected and self.selected_rect.contains(pos) and self.current_tool != ToolType.NONE:
            self.is_drawing = True
            if self.current_tool == ToolType.PEN:
                self.active_drawing_item = PenItem(self.current_color, 2)
                self.active_drawing_item.add_point(pos)
            elif self.current_tool == ToolType.MARKER:
                self.active_drawing_item = MarkerItem(self.current_color, 15)
                self.active_drawing_item.add_point(pos)
            elif self.current_tool == ToolType.LINE:
                self.active_drawing_item = LineItem(pos, self.current_color, 2)
            elif self.current_tool == ToolType.ARROW:
                self.active_drawing_item = ArrowItem(pos, self.current_color, 2)
            elif self.current_tool == ToolType.RECT:
                self.active_drawing_item = RectItem(pos, self.current_color, 2)
            elif self.current_tool == ToolType.BLUR:
                self.active_drawing_item = BlurItem(pos)
            elif self.current_tool == ToolType.TEXT:
                self.is_drawing = False  # Text is handled by text editor creation
                self.start_text_editing(pos)
            return

        # Creating initial selection check
        if not self.is_selected:
            self.is_selecting = True
            self.select_start_pos = pos
            self.selected_rect = QRect(pos, pos)
            self.update()

    def mouseMoveEvent(self, event):
        pos = event.position().toPoint()
        
        # Update cursor shape when hovering
        self.update_cursor_shape(pos)

        # 1. Update initial selection
        if self.is_selecting:
            self.selected_rect = QRect(self.select_start_pos, pos).normalized()
            self.update()
            return

        # 2. Resizing selection
        if self.dragging_handle != -1:
            idx = self.dragging_handle
            r = self.selected_rect
            
            if idx == 0:  # TL
                self.selected_rect = QRect(pos, self.anchor_point).normalized()
            elif idx == 1:  # TM
                self.selected_rect = QRect(QPoint(r.left(), pos.y()), QPoint(r.right(), self.resize_anchor_val)).normalized()
            elif idx == 2:  # TR
                self.selected_rect = QRect(QPoint(self.anchor_point.x(), pos.y()), QPoint(pos.x(), self.anchor_point.y())).normalized()
            elif idx == 3:  # MR
                self.selected_rect = QRect(QPoint(self.resize_anchor_val, r.top()), QPoint(pos.x(), r.bottom())).normalized()
            elif idx == 4:  # BR
                self.selected_rect = QRect(self.anchor_point, pos).normalized()
            elif idx == 5:  # BM
                self.selected_rect = QRect(QPoint(r.left(), self.resize_anchor_val), QPoint(r.right(), pos.y())).normalized()
            elif idx == 6:  # BL
                self.selected_rect = QRect(QPoint(pos.x(), self.anchor_point.y()), QPoint(self.anchor_point.x(), pos.y())).normalized()
            elif idx == 7:  # ML
                self.selected_rect = QRect(QPoint(pos.x(), r.top()), QPoint(self.resize_anchor_val, r.bottom())).normalized()
            
            self.position_toolbars()
            self.update()
            return

        # 3. Moving selection
        if self.is_moving_selection:
            new_tl = pos - self.drag_start_offset
            # Bounds check
            self.selected_rect.moveTopLeft(new_tl)
            if self.selected_rect.left() < 0:
                self.selected_rect.moveLeft(0)
            if self.selected_rect.right() > self.width():
                self.selected_rect.moveRight(self.width())
            if self.selected_rect.top() < 0:
                self.selected_rect.moveTop(0)
            if self.selected_rect.bottom() > self.height():
                self.selected_rect.moveBottom(self.height())
            
            self.position_toolbars()
            self.update()
            return

        # 4. Drawing annotation
        if self.is_drawing and self.active_drawing_item:
            # Constrain drawing to selected rect
            constrained_pos = QPoint(
                max(self.selected_rect.left(), min(pos.x(), self.selected_rect.right())),
                max(self.selected_rect.top(), min(pos.y(), self.selected_rect.bottom()))
            )
            
            if isinstance(self.active_drawing_item, (PenItem, MarkerItem)):
                self.active_drawing_item.add_point(constrained_pos)
            else:
                self.active_drawing_item.update_end(constrained_pos)
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return

        # 1. Finished initial selection
        if self.is_selecting:
            self.is_selecting = False
            # Verify selection is not tiny/accidental click
            if self.selected_rect.width() > 5 and self.selected_rect.height() > 5:
                self.is_selected = True
                self.position_toolbars()
            else:
                self.selected_rect = QRect()
            self.update()
            return

        # 2. Finished resizing selection
        if self.dragging_handle != -1:
            self.dragging_handle = -1
            self.anchor_point = None
            self.position_toolbars()
            self.update()
            return

        # 3. Finished moving selection
        if self.is_moving_selection:
            self.is_moving_selection = False
            self.position_toolbars()
            self.update()
            return

        # 4. Finished drawing item
        if self.is_drawing and self.active_drawing_item:
            self.drawings.append(self.active_drawing_item)
            self.redo_stack.clear()
            self.active_drawing_item = None
            self.is_drawing = False
            self.update()

    # Text Editing Helpers
    def start_text_editing(self, pos: QPoint):
        self.text_editor = QLineEdit(self)
        self.text_editor.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        self.text_editor.setStyleSheet(f"""
            QLineEdit {{
                background: rgba(15, 15, 20, 0.85);
                border: 1px dashed {self.current_color.name()};
                color: {self.current_color.name()};
                padding: 1px 3px;
                border-radius: 4px;
            }}
        """)
        self.text_editor.setMinimumWidth(120)
        self.text_editor.textChanged.connect(self.adjust_editor_width)
        
        # Key capture & focus out overrides via event filter
        self.text_editor.installEventFilter(self)
        
        self.text_editor.move(pos)
        self.text_editor.show()
        self.text_editor.setFocus()
        self.text_editor_pos = pos

    def adjust_editor_width(self, text):
        if not self.text_editor:
            return
        fm = self.text_editor.fontMetrics()
        w = max(120, fm.horizontalAdvance(text) + 20)
        # Keep inside selected rect boundary
        max_w = self.selected_rect.right() - self.text_editor.x() - 5
        w = min(w, max_w)
        self.text_editor.setFixedWidth(int(w))

    def finish_text_editing(self):
        if not self.text_editor:
            return
        text = self.text_editor.text().strip()
        if text:
            item = TextItem(self.text_editor_pos, text, self.current_color, self.text_editor.font())
            self.drawings.append(item)
            self.redo_stack.clear()
            self.update()
        self.text_editor.removeEventFilter(self)
        self.text_editor.deleteLater()
        self.text_editor = None

    def cancel_text_editing(self):
        if not self.text_editor:
            return
        self.text_editor.removeEventFilter(self)
        self.text_editor.deleteLater()
        self.text_editor = None

    # Handle text editor key presses / focus out via eventFilter
    def eventFilter(self, obj, event):
        if obj is self.text_editor:
            if event.type() == event.Type.KeyPress:
                if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                    self.finish_text_editing()
                    return True
                elif event.key() == Qt.Key.Key_Escape:
                    self.cancel_text_editing()
                    return True
            elif event.type() == event.Type.FocusOut:
                # Delay to prevent deleting itself in the middle of layout calls
                self.finish_text_editing()
                return True
        return super().eventFilter(obj, event)

    # Drawing and rendering
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # 1. Render screen grab background
        painter.drawPixmap(self.rect(), self.original_pixmap)

        # 2. Draw dim dark fill
        painter.save()
        painter.fillRect(self.rect(), QColor(0, 0, 0, 130))  # ~50% translucent dim
        painter.restore()

        # 3. Draw selected area (original bright screen + drawings)
        if self.selected_rect.isValid() and not self.selected_rect.isEmpty():
            painter.drawPixmap(self.selected_rect, self.original_pixmap, self.selected_rect)

            painter.save()
            painter.setClipRect(self.selected_rect)
            # Draw annotation shapes
            for item in self.drawings:
                item.draw(painter, self.original_pixmap)
            if self.active_drawing_item:
                self.active_drawing_item.draw(painter, self.original_pixmap)
            painter.restore()

            # Draw selection borders
            border_pen = QPen(QColor("#7c3aed"), 1.5, Qt.PenStyle.SolidLine)
            painter.setPen(border_pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(self.selected_rect)

            # Draw dimension bubble
            dim_text = f"{self.selected_rect.width()} × {self.selected_rect.height()}"
            painter.save()
            painter.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
            fm = painter.fontMetrics()
            text_w = fm.horizontalAdvance(dim_text)
            text_h = fm.height()

            bubble_margin = 6
            bubble_w = text_w + bubble_margin * 2
            bubble_h = text_h + bubble_margin * 2

            bubble_x = self.selected_rect.left()
            bubble_y = self.selected_rect.top() - bubble_h - 6
            if bubble_y < 0:
                bubble_y = self.selected_rect.top() + 6

            bubble_rect = QRect(int(bubble_x), int(bubble_y), int(bubble_w), int(bubble_h))

            # Draw sleek bubble rect
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(15, 15, 20, 230))
            painter.drawRoundedRect(bubble_rect, 4, 4)

            # Draw text
            painter.setPen(QColor("#ffffff"))
            painter.drawText(
                bubble_rect.left() + bubble_margin,
                bubble_rect.top() + bubble_margin + fm.ascent(),
                dim_text
            )
            painter.restore()

            # Draw figma-style handles
            if self.is_selected:
                painter.save()
                for rect in self.get_handle_rects():
                    painter.setPen(QPen(QColor("#7c3aed"), 1.5))
                    painter.setBrush(QColor("#ffffff"))
                    painter.drawEllipse(rect)
                painter.restore()

    def undo_last_draw(self):
        if self.text_editor:
            self.cancel_text_editing()
        if self.drawings:
            item = self.drawings.pop()
            self.redo_stack.append(item)
            self.update()

    def redo_last_draw(self):
        if self.text_editor:
            self.cancel_text_editing()
        if self.redo_stack:
            item = self.redo_stack.pop()
            self.drawings.append(item)
            self.update()

    # Screenshot Actions
    def get_final_screenshot(self) -> QPixmap:
        final_pixmap = self.original_pixmap.copy()
        
        painter = QPainter(final_pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setClipRect(self.selected_rect)
        for item in self.drawings:
            item.draw(painter, self.original_pixmap)
        painter.end()

        return final_pixmap.copy(self.selected_rect)

    def copy_to_clipboard(self):
        if not self.selected_rect.isValid() or self.selected_rect.isEmpty():
            return
        
        pixmap = self.get_final_screenshot()
        clipboard = QGuiApplication.clipboard()
        clipboard.setPixmap(pixmap)
        self.close()

    def save_to_file(self):
        if not self.selected_rect.isValid() or self.selected_rect.isEmpty():
            return

        pixmap = self.get_final_screenshot()
        
        # Prompt user to choose file
        start_dir = self.last_directory if self.last_directory else QDir.homePath()
        file_path, selected_filter = QFileDialog.getSaveFileName(
            self, 
            "Сохранить снимок экрана", 
            f"{start_dir}/FastShot_{QDateTime.currentDateTime().toString('yyyyMMdd_hhmmss')}.png",
            "PNG Image (*.png);;JPEG Image (*.jpg);;BMP Image (*.bmp)"
        )

        if file_path:
            # Save format depending on selected filter
            fmt = "PNG"
            if ".jpg" in file_path.lower() or ".jpeg" in file_path.lower():
                fmt = "JPG"
            elif ".bmp" in file_path.lower():
                fmt = "BMP"
                
            success = pixmap.save(file_path, fmt)
            if success:
                # Save directory for next time
                self.last_directory = QFileInfo(file_path).absolutePath()
                self.close()
            else:
                QMessageBox.critical(self, "Ошибка", "Не удалось сохранить файл.")

    def print_screenshot(self):
        if not self.selected_rect.isValid() or self.selected_rect.isEmpty():
            return

        pixmap = self.get_final_screenshot()
        
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        printer.setDocName("FastShot Screenshot")
        
        dialog = QPrintDialog(printer, self)
        if dialog.exec() == QPrintDialog.DialogCode.Accepted:
            painter = QPainter(printer)
            # Scale screenshot to fit printed page
            rect = painter.viewport()
            size = pixmap.size()
            size.scale(rect.size(), Qt.AspectRatioMode.KeepAspectRatio)
            painter.setViewport(rect.x(), rect.y(), size.width(), size.height())
            painter.setWindow(pixmap.rect())
            painter.drawPixmap(0, 0, pixmap)
            painter.end()
            self.close()

    def closeEvent(self, event):
        self.closed.emit()
        super().closeEvent(event)
