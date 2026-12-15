"""Base entity: one device per printer, state pushed by the printer object."""

from __future__ import annotations

from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN
from .printer import AiyinPrinter


class AiyinEntity(Entity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, printer: AiyinPrinter, key: str) -> None:
        self._printer = printer
        self._attr_translation_key = key
        self._attr_unique_id = f"{printer.address}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, printer.address)},
            connections={(CONNECTION_BLUETOOTH, printer.address)},
            name=printer.entry.title,
            manufacturer="AiYin",
        )

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self._printer.async_add_listener(self.async_write_ha_state))
