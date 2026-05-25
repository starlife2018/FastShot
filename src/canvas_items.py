import math
from PyQt6.QtCore import QPoint, QRect, QPointF, Qt
from PyQt6.QtGui import QPainter, QPen, QColor, QBrush, QFont, QPolygonF, QPixmap

class CanvasItem:
    def __init__(self, color: QColor, width: int = 2):
        self.color = QColor(color)
        self.width = width

    def draw(self, painter: QPainter, base_pixmap=None):
        pass


class PenItem(CanvasItem):
    def __init__(self, color: QColor, width: int = 2):
        super().__init__(color, width)
        self.points = []

    def add_point(self, point: QPoint):
        self.points.append(point)

    def draw(self, painter: QPainter, base_pixmap=None):
        if len(self.points) < 2:
            return
        
        pen = QPen(self.color, self.width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        
        for i in range(len(self.points) - 1):
            painter.drawLine(self.points[i], self.points[i + 1])


class MarkerItem(CanvasItem):
    def __init__(self, color: QColor, width: int = 15):
        # Force a semi-transparent version of the color
        marker_color = QColor(color)
        marker_color.setAlpha(100)  # semi-transparent
        super().__init__(marker_color, width)
        self.points = []

    def add_point(self, point: QPoint):
        self.points.append(point)

    def draw(self, painter: QPainter, base_pixmap=None):
        if len(self.points) < 2:
            return
        
        # Save painter state to draw with transparency correctly
        painter.save()
        # Use CompositionMode_SourceOver so transparency stacks nicely
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        
        pen = QPen(self.color, self.width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        
        for i in range(len(self.points) - 1):
            painter.drawLine(self.points[i], self.points[i + 1])
            
        painter.restore()


class LineItem(CanvasItem):
    def __init__(self, start: QPoint, color: QColor, width: int = 2):
        super().__init__(color, width)
        self.start = start
        self.end = start

    def update_end(self, end: QPoint):
        self.end = end

    def draw(self, painter: QPainter, base_pixmap=None):
        pen = QPen(self.color, self.width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawLine(self.start, self.end)


class ArrowItem(CanvasItem):
    def __init__(self, start: QPoint, color: QColor, width: int = 2):
        super().__init__(color, width)
        self.start = start
        self.end = start

    def update_end(self, end: QPoint):
        self.end = end

    def draw(self, painter: QPainter, base_pixmap=None):
        if self.start == self.end:
            return
            
        # Draw the arrow shaft line
        pen = QPen(self.color, self.width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawLine(self.start, self.end)
        
        # Draw the arrowhead (filled triangle)
        dx = self.end.x() - self.start.x()
        dy = self.end.y() - self.start.y()
        length = math.hypot(dx, dy)
        
        if length > 4:
            dx /= length
            dy /= length
            
            # Size of the arrow head
            arrow_size = max(12.0, self.width * 4.0)
            angle = math.pi / 6.0  # 30 degrees wing angle
            
            # Left wing
            lx = self.end.x() - arrow_size * (dx * math.cos(angle) - dy * math.sin(angle))
            ly = self.end.y() - arrow_size * (dx * math.sin(angle) + dy * math.cos(angle))
            
            # Right wing
            rx = self.end.x() - arrow_size * (dx * math.cos(angle) + dy * math.sin(angle))
            ry = self.end.y() - arrow_size * (-dx * math.sin(angle) + dy * math.cos(angle))
            
            # Draw filled triangle
            painter.save()
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(self.color))
            arrow_head = QPolygonF([
                QPointF(self.end),
                QPointF(lx, ly),
                QPointF(rx, ry)
            ])
            painter.drawPolygon(arrow_head)
            painter.restore()


class RectItem(CanvasItem):
    def __init__(self, start: QPoint, color: QColor, width: int = 2):
        super().__init__(color, width)
        self.start = start
        self.end = start

    def update_end(self, end: QPoint):
        self.end = end

    def draw(self, painter: QPainter, base_pixmap=None):
        pen = QPen(self.color, self.width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.MiterJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        rect = QRect(self.start, self.end).normalized()
        painter.drawRect(rect)


class TextItem(CanvasItem):
    def __init__(self, pos: QPoint, text: str, color: QColor, font: QFont):
        # Typically text doesn't need pen width
        super().__init__(color)
        self.pos = pos
        self.text = text
        self.font = font

    def draw(self, painter: QPainter, base_pixmap=None):
        if not self.text:
            return
        painter.save()
        painter.setPen(self.color)
        painter.setFont(self.font)
        # Adjust y slightly so it aligns with cursor top-left
        fm = painter.fontMetrics()
        painter.drawText(self.pos.x(), self.pos.y() + fm.ascent(), self.text)
        painter.restore()

class BlurItem(CanvasItem):
    def __init__(self, start: QPoint, width: int = 15):
        # Color isn't strictly used for pixelation/blur, but passed to base class
        super().__init__(QColor(Qt.GlobalColor.transparent), width)
        self.start = start
        self.end = start

    def update_end(self, end: QPoint):
        self.end = end

    def draw(self, painter: QPainter, base_pixmap=None):
        rect = QRect(self.start, self.end).normalized()
        if rect.isEmpty() or not base_pixmap:
            return
            
        # To avoid reading out of bounds
        rect = rect.intersected(base_pixmap.rect())
        if rect.isEmpty():
            return
            
        # Get the sub-pixmap
        sub_pix = base_pixmap.copy(rect)
        
        # True Blur effect using QGraphicsBlurEffect
        from PyQt6.QtWidgets import QGraphicsScene, QGraphicsPixmapItem, QGraphicsBlurEffect
        
        scene = QGraphicsScene()
        item = QGraphicsPixmapItem(sub_pix)
        effect = QGraphicsBlurEffect()
        effect.setBlurRadius(25)  # Strong blur radius
        item.setGraphicsEffect(effect)
        scene.addItem(item)
        
        blurred_pix = QPixmap(sub_pix.size())
        blurred_pix.fill(Qt.GlobalColor.transparent)
        p = QPainter(blurred_pix)
        # Disable antialiasing on this internal painter to prevent border bleeding
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        scene.render(p)
        p.end()
        
        painter.save()
        painter.drawPixmap(rect.topLeft(), blurred_pix)
        painter.restore()
