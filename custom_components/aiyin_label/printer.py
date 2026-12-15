"""BLE transport for AiYin label printers (goes through HA's Bluetooth stack / proxies)."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
import logging

from bleak_retry_connector import BleakClientWithServiceCache, establish_connection
from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError

from .const import (
    CMD_ENABLE,
    CMD_FORM_FEED,
    CMD_GET_BATTERY,
    CMD_GET_STATUS,
    CMD_PAPER_GAP,
    CMD_SET_DENSITY,
    CMD_STOP,
    CMD_WAKE,
    CONF_START_MARGIN,
    DEFAULT_START_MARGIN_MM,
    NOTIFY_CHAR,
    STATUS_CHARGING,
    STATUS_COVER_OPEN,
    STATUS_OVERHEATED,
    STATUS_PAPER_OUT,
    WRITE_CHAR,
)

_LOGGER = logging.getLogger(__name__)

DEFAULT_CHUNK_DELAY = 0.015


@dataclass
class PrinterStatus:
    """Last known state; None = never read."""

    battery: int | None = None
    charging: bool | None = None
    paper_out: bool | None = None
    cover_open: bool | None = None
    overheated: bool | None = None


class _Link:
    """An open connection: chunked writes plus a queue of notifications."""

    def __init__(self, client: BleakClientWithServiceCache, chunk: int, chunk_delay: float) -> None:
        self._client = client
        self._chunk = chunk
        self._chunk_delay = chunk_delay
        self.rx: asyncio.Queue[bytes] = asyncio.Queue()

    async def send(self, data: bytes) -> None:
        for i in range(0, len(data), self._chunk):
            await self._client.write_gatt_char(
                WRITE_CHAR, data[i : i + self._chunk], response=False
            )
            if self._chunk_delay:
                await asyncio.sleep(self._chunk_delay)

    async def wait_reply(self, timeout: float) -> bytes | None:
        try:
            return await asyncio.wait_for(self.rx.get(), timeout)
        except TimeoutError:
            return None

    def drain(self) -> None:
        while not self.rx.empty():
            self.rx.get_nowait()

    async def query(self, command: bytes) -> bytes | None:
        self.drain()
        await self.send(command)
        return await self.wait_reply(2)


class AiyinPrinter:
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.address: str = entry.data[CONF_ADDRESS].upper()
        self.status = PrinterStatus()
        self._lock = asyncio.Lock()
        self._listeners: list[Callable[[], None]] = []

    @property
    def start_margin_mm(self) -> float:
        return float(self.entry.options.get(CONF_START_MARGIN, DEFAULT_START_MARGIN_MM))

    @callback
    def async_add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    @callback
    def _notify_listeners(self) -> None:
        for listener in list(self._listeners):
            listener()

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

    @asynccontextmanager
    async def _connect(self, chunk_delay: float) -> AsyncIterator[_Link]:
        async with self._lock:
            device = bluetooth.async_ble_device_from_address(
                self.hass, self.address, connectable=True
            )
            if device is None:
                raise HomeAssistantError(self._not_found_reason())

            client = await establish_connection(
                BleakClientWithServiceCache, device, f"AiYin {self.address}", max_attempts=3
            )
            try:
                chunk = max(20, min(client.mtu_size - 3, 200))
                link = _Link(client, chunk, chunk_delay)

                def _on_notify(_sender, data: bytearray) -> None:
                    _LOGGER.debug("RX %s", bytes(data).hex())
                    link.rx.put_nowait(bytes(data))

                await client.start_notify(NOTIFY_CHAR, _on_notify)
                _LOGGER.debug("Connected via %s, chunk %d", device.details, chunk)
                yield link
            finally:
                await client.disconnect()
                self._notify_listeners()

    async def _read_status(self, link: _Link) -> None:
        """Query status and battery. Replies that do not have the expected shape are ignored."""
        reply = await link.query(CMD_GET_STATUS)
        _LOGGER.debug("Status reply: %s", reply.hex() if reply else None)
        if reply is not None and len(reply) == 1:
            bits = reply[0]
            self.status.cover_open = bool(bits & STATUS_COVER_OPEN)
            self.status.paper_out = bool(bits & STATUS_PAPER_OUT)
            self.status.charging = bool(bits & STATUS_CHARGING)
            self.status.overheated = bool(bits & STATUS_OVERHEATED)

        reply = await link.query(CMD_GET_BATTERY)
        _LOGGER.debug("Battery reply: %s", reply.hex() if reply else None)
        if reply is not None and len(reply) == 2 and reply[1] <= 100:
            self.status.battery = reply[1]

    async def async_refresh_status(self) -> None:
        async with self._connect(DEFAULT_CHUNK_DELAY) as link:
            await self._read_status(link)

    async def print_raster(
        self, raster: bytes, rows: int, *, copies: int, density: int, chunk_delay: float
    ) -> None:
        async with self._connect(chunk_delay) as link:
            await self._read_status(link)
            if self.status.cover_open:
                raise HomeAssistantError("The printer cover is open")
            if self.status.paper_out:
                raise HomeAssistantError("The printer is out of labels")
            if self.status.overheated:
                raise HomeAssistantError("The printer is overheated; let it cool down")

            link.drain()
            await link.send(CMD_SET_DENSITY + bytes([density]))
            await link.wait_reply(2)

            header = bytes([0x1D, 0x76, 0x30, 0x00, 0x0C, 0x00]) + rows.to_bytes(2, "little")
            for n in range(copies):
                link.drain()
                await link.send(CMD_PAPER_GAP)
                await link.wait_reply(2)
                await link.send(CMD_WAKE)
                await link.send(CMD_ENABLE)
                await link.send(header + raster)
                await link.send(CMD_FORM_FEED)
                link.drain()
                await link.send(CMD_STOP)

                loop = asyncio.get_running_loop()
                deadline = loop.time() + 60
                while True:
                    left = deadline - loop.time()
                    reply = await link.wait_reply(left) if left > 0 else None
                    if reply is None:
                        raise HomeAssistantError(f"No acknowledgement from printer (copy {n + 1})")
                    if b"\xaa" in reply or b"OK" in reply:
                        break

            # Pick up "out of labels" after the last one, and the new battery level.
            try:
                await self._read_status(link)
            except Exception:  # noqa: BLE001 - the print itself succeeded
                _LOGGER.debug("Status read after printing failed", exc_info=True)
