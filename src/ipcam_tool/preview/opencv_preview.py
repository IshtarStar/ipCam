import cv2
from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QLabel

class OpenCVPreviewWidget(QLabel):
    """
    Minimal: RTSP/HTTP stream via OpenCV VideoCapture.
    Robustheit variiert je nach Kamera/Codec. Später ersetzbar durch FFmpeg/GStreamer.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAlignment(Qt.AlignCenter)
        self.setText("No stream")
        self._cap = None
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(33)  # ~30 FPS target

    def start(self, url: str):
        self.stop()
        self.setText("Connecting…")
        self._cap = cv2.VideoCapture(url)
        # Optional: kleinere Buffer / niedrigere Latenz (wirkt nicht überall)
        try:
            self._cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        except Exception:
            pass

    def stop(self):
        if self._cap is not None:
            try:
                self._cap.release()
            except Exception:
                pass
        self._cap = None
        self.setText("No stream")

    def _tick(self):
        if self._cap is None:
            return
        ok, frame = self._cap.read()
        if not ok or frame is None:
            # Nicht spammen – kurze Anzeige reicht
            self.setText("No frames (check URL/credentials)")
            return

        # BGR -> RGB
        frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, ch = frame.shape
        bytes_per_line = ch * w
        img = QImage(frame.data, w, h, bytes_per_line, QImage.Format_RGB888)
        pix = QPixmap.fromImage(img)
        self.setPixmap(pix.scaled(self.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def closeEvent(self, event):
        self.stop()
        super().closeEvent(event)
