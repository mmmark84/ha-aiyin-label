"""Constants for AiYin-based BLE label printers (e.g. D11s)."""

DOMAIN = "aiyin_label"
VERSION = "0.1.6"

PANEL_URL_PATH = "aiyin-label"
STATIC_URL = "/aiyin_label_static"

# Service 000018f0 (one of four equivalent services on the D11s)
WRITE_CHAR = "00002af1-0000-1000-8000-00805f9b34fb"
NOTIFY_CHAR = "00002af0-0000-1000-8000-00805f9b34fb"

HEAD_WIDTH_PX = 96  # 12 bytes per row, 203 dpi
DOTS_PER_MM = 8

CMD_SET_DENSITY = bytes([0x10, 0xFF, 0x10, 0x00])  # + density byte
CMD_PAPER_GAP = bytes([0x10, 0xFF, 0x84, 0x00])
CMD_WAKE = bytes(12)
CMD_ENABLE = bytes([0x10, 0xFF, 0xFE, 0x01])
CMD_FORM_FEED = bytes([0x1D, 0x0C])
CMD_STOP = bytes([0x10, 0xFF, 0xFE, 0x45])
