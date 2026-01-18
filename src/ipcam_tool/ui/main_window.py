import asyncio
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLineEdit, QTableWidget, QTableWidgetItem,
    QLabel, QMessageBox
)

from ipcam_tool.core.models import Device
from ipcam_tool.discover.net import guess_local_ipv4, default_network_cidr
from ipcam_tool.discover.probe import scan_network, COMMON_CAM_PORTS
from ipcam_tool.preview.opencv_preview import OpenCVPreviewWidget

class ScanWorker(QThread):
    found = Signal(dict)
    error = Signal(str)

    def __init__(self, cidr: str, parent=None):
        super().__init__(parent)
        self.cidr = cidr

    def run(self):
        try:
            res = asyncio.run(scan_network(self.cidr, ports=COMMON_CAM_PORTS))
            self.found.emit(res)
        except Exception as e:
            self.error.emit(str(e))

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("IP Camera Scanner")
        self.resize(1100, 650)

        self.devices: dict[str, Device] = {}

        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)

        # Top bar
        top = QHBoxLayout()
        layout.addLayout(top)

        self.cidr_input = QLineEdit()
        local_ip = guess_local_ipv4()
        self.cidr_input.setText(default_network_cidr(local_ip, 24))
        top.addWidget(QLabel("CIDR:"))
        top.addWidget(self.cidr_input, 1)

        self.scan_btn = QPushButton("Scan")
        self.scan_btn.clicked.connect(self.on_scan)
        top.addWidget(self.scan_btn)

        self.stop_btn = QPushButton("Stop Preview")
        self.stop_btn.clicked.connect(self.on_stop_preview)
        top.addWidget(self.stop_btn)

        # Middle: table + preview
        mid = QHBoxLayout()
        layout.addLayout(mid, 1)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["IP", "Open Ports", "Hints"])
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.itemSelectionChanged.connect(self.on_select)
        self.table.horizontalHeader().setStretchLastSection(True)
        mid.addWidget(self.table, 1)

        right = QVBoxLayout()
        mid.addLayout(right, 1)

        self.preview = OpenCVPreviewWidget()
        self.preview.setMinimumHeight(320)
        right.addWidget(self.preview, 1)

        btns = QHBoxLayout()
        right.addLayout(btns)

        self.rtsp_btn = QPushButton("Preview RTSP")
        self.rtsp_btn.clicked.connect(self.on_preview_rtsp)
        btns.addWidget(self.rtsp_btn)

        self.web_btn = QPushButton("Open Web Hint")
        self.web_btn.clicked.connect(self.on_open_web_hint)
        btns.addWidget(self.web_btn)

        self.status = QLabel("Ready")
        self.status.setAlignment(Qt.AlignLeft)
        layout.addWidget(self.status)

        self._scan_worker = None

    def on_scan(self):
        cidr = self.cidr_input.text().strip()
        if not cidr:
            return
        self.scan_btn.setEnabled(False)
        self.status.setText(f"Scanning {cidr} …")
        self.table.setRowCount(0)
        self.devices.clear()

        self._scan_worker = ScanWorker(cidr)
        self._scan_worker.found.connect(self._on_scan_found)
        self._scan_worker.error.connect(self._on_scan_error)
        self._scan_worker.finished.connect(lambda: self.scan_btn.setEnabled(True))
        self._scan_worker.start()

    def _on_scan_error(self, msg: str):
        self.status.setText("Scan failed")
        QMessageBox.critical(self, "Scan error", msg)

    def _on_scan_found(self, found: dict):
        # found: {ip: set(ports)}
        for ip, ports in found.items():
            dev = Device(ip=ip, open_ports=set(ports))
            self.devices[ip] = dev

        self._render_table()
        self.status.setText(f"Found {len(self.devices)} hosts with camera-like ports")

    def _render_table(self):
        self.table.setRowCount(0)
        for ip, dev in sorted(self.devices.items(), key=lambda x: x[0]):
            row = self.table.rowCount()
            self.table.insertRow(row)

            self.table.setItem(row, 0, QTableWidgetItem(ip))
            self.table.setItem(row, 1, QTableWidgetItem(", ".join(map(str, sorted(dev.open_ports)))))
            hints = []
            if dev.has_rtsp: hints.append("RTSP")
            if dev.has_http: hints.append("HTTP")
            self.table.setItem(row, 2, QTableWidgetItem(" / ".join(hints) if hints else "-"))

    def _selected_device(self) -> Device | None:
        items = self.table.selectedItems()
        if not items:
            return None
        ip = items[0].text()
        return self.devices.get(ip)

    def on_select(self):
        dev = self._selected_device()
        if not dev:
            return
        self.status.setText(f"Selected {dev.ip} ports={sorted(dev.open_ports)}")

    def on_preview_rtsp(self):
        dev = self._selected_device()
        if not dev:
            return

        self.status.setText(f"Trying to discover stream for {dev.ip}...")

        # 1. Versuch: ONVIF (häufig bei Eufy/modernen Cams auf Port 8000 oder 8899)
        onvif_url = None
        for port in [8000, 8899]:
            if port in dev.open_ports:
                onvif_url = get_rtsp_url(dev.ip, port=port)
                if onvif_url:
                    break

        if onvif_url:
            url = onvif_url
            self.status.setText(f"Preview (ONVIF): {url}")
        else:
            # 2. Versuch: Brute-Force via IP (nutzt die Liste in opencv_preview.py)
            # Wir geben nur die IP, das Widget probiert dann Pfade wie /live, /stream1 etc.
            url = dev.ip
            self.status.setText(f"Preview (Brute-Force): rtsp://{url}...")

        self.preview.start(url)

    def on_open_web_hint(self):
        dev = self._selected_device()
        if not dev:
            return
        # Nur "Hint": echte Integration wäre QDesktopServices.openUrl(...)
        if 443 in dev.open_ports:
            self.status.setText(f"Web UI: https://{dev.ip}/")
        elif 80 in dev.open_ports:
            self.status.setText(f"Web UI: http://{dev.ip}/")
        else:
            self.status.setText("No HTTP ports found")

    def on_stop_preview(self):
        self.preview.stop()
        self.status.setText("Preview stopped")
