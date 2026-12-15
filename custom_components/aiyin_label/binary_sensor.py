"""Labels empty, cover open, charging. Read whenever a label is printed or the status is refreshed."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_ON, STATE_OFF, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .const import DATA_PRINTERS, DOMAIN
from .entity import AiyinEntity
from .printer import AiyinPrinter

SENSORS = {
    "paper_out": BinarySensorDeviceClass.PROBLEM,
    "cover_open": BinarySensorDeviceClass.OPENING,
    "charging": BinarySensorDeviceClass.BATTERY_CHARGING,
}


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    printer = hass.data[DOMAIN][DATA_PRINTERS][entry.entry_id]
    async_add_entities(StatusBinarySensor(printer, key, dc) for key, dc in SENSORS.items())


class StatusBinarySensor(AiyinEntity, BinarySensorEntity, RestoreEntity):
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self, printer: AiyinPrinter, key: str, device_class: BinarySensorDeviceClass
    ) -> None:
        super().__init__(printer, key)
        self._key = key
        self._attr_device_class = device_class

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if getattr(self._printer.status, self._key) is None:
            last = await self.async_get_last_state()
            if last is not None and last.state in (STATE_ON, STATE_OFF):
                setattr(self._printer.status, self._key, last.state == STATE_ON)

    @property
    def is_on(self) -> bool | None:
        return getattr(self._printer.status, self._key)
