"""Button that connects to the printer just to read battery and status."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DATA_PRINTERS, DOMAIN
from .entity import AiyinEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities(
        [RefreshButton(hass.data[DOMAIN][DATA_PRINTERS][entry.entry_id], "refresh_status")]
    )


class RefreshButton(AiyinEntity, ButtonEntity):
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    async def async_press(self) -> None:
        await self._printer.async_refresh_status()
