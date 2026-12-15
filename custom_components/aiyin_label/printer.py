"""BLE transport for AiYin label printers (goes through HA's Bluetooth stack / proxies)."""

from __future__ import annotations

import asyncio
import logging

from bleak_retry_connector import BleakClientWithServiceCache, establish_connection
from homeassistant.components import bluetooth
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from .const import (
    CMD_ENABLE,
    CMD_FORM_FEED,
    CMD_PAPER_GAP,
    CMD_SET_DENSITY,
    CMD_STOP,
    CMD_WAKE,
    NOTIFY_CHAR,
    WRITE_CHAR,
)

_LOGGER = logging.getLogger(__name__)


class AiyinPrinter:
    def __init__(self, hass: HomeAssistant, address: str) -> None:
        self.hass = hass
        self.address = address
        self._lock = asyncio.Lock()

    def _not_found_reason(self) -> str:
        """Explain why no connectable device is known: not seen at all, or seen by a passive scanner only."""
        info = bluetooth.async_last_service_info(self.hass, self.address, connectable=False)
        if info is None:
            return (
                f"Printer {self.address} is not seen by any Bluetooth adapter or proxy. "
                "Check that it is switched on, that the phone app is not connected to it, "
                "and that the MAC address is correct."
            )
        scanner = bluetooth.async_scanner_by_source(self.hass, info.source)
        source = getattr(scanner, "name", None) or info.source
        return (
            f"Printer {self.address} is only seen by {source} ({info.rssi} dBm), which cannot "
            "make connections. Move it closer to an ESPHome Bluetooth proxy with active connections."
        )

    async def print_raster(
        self, raster: bytes, rows: int, *, copies: int, density: int, chunk_delay: float
    ) -> None:
        async with self._lock:
            device = bluetooth.async_ble_device_from_address(
                self.hass, self.address, connectable=True
            )
            if device is None:
                raise HomeAssistantError(self._not_found_reason())

            client = await establish_connection(
                BleakClientWithServiceCache, device, f"AiYin {self.address}", max_attempts=3
            )
            rx: asyncio.Queue[bytes] = asyncio.Queue()

            def _on_notify(_sender, data: bytearray) -> None:
                _LOGGER.debug("RX %s", bytes(data).hex())
                rx.put_nowait(bytes(data))

            try:
                await client.start_notify(NOTIFY_CHAR, _on_notify)
                chunk = max(20, min(client.mtu_size - 3, 200))
                _LOGGER.debug("Connected via %s, chunk %d", device.details, chunk)

                async def send(data: bytes) -> None:
                    for i in range(0, len(data), chunk):
                        await client.write_gatt_char(WRITE_CHAR, data[i : i + chunk], response=False)
                        if chunk_delay:
                            await asyncio.sleep(chunk_delay)

                async def wait_reply(timeout: float) -> bytes | None:
                    try:
                        return await asyncio.wait_for(rx.get(), timeout)
                    except TimeoutError:
                        return None

                def drain() -> None:
                    while not rx.empty():
                        rx.get_nowait()

                await send(CMD_SET_DENSITY + bytes([density]))
                await wait_reply(2)

                header = bytes([0x1D, 0x76, 0x30, 0x00, 0x0C, 0x00]) + rows.to_bytes(2, "little")
                for n in range(copies):
                    drain()
                    await send(CMD_PAPER_GAP)
                    await wait_reply(2)
                    await send(CMD_WAKE)
                    await send(CMD_ENABLE)
                    await send(header + raster)
                    await send(CMD_FORM_FEED)
                    drain()
                    await send(CMD_STOP)

                    loop = asyncio.get_running_loop()
                    deadline = loop.time() + 60
                    while True:
                        left = deadline - loop.time()
                        reply = await wait_reply(left) if left > 0 else None
                        if reply is None:
                            raise HomeAssistantError(f"No acknowledgement from printer (copy {n + 1})")
                        if b"\xaa" in reply or b"OK" in reply:
                            break
            finally:
                await client.disconnect()
