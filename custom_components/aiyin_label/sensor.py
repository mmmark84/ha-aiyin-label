"""Battery level. Read whenever a label is printed or the status is refreshed."""

from __future__ import annotations

from homeassistant.components.sensor import RestoreSensor, SensorDeviceClass, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DATA_PRINTERS, DOMAIN
from .entity import AiyinEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([BatterySensor(hass.data[DOMAIN][DATA_PRINTERS][entry.entry_id], "battery")])


class BatterySensor(AiyinEntity, RestoreSensor):
    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if self._printer.status.battery is None:
            last = await self.async_get_last_sensor_data()
            if last is not None and last.native_value is not None:
                try:
                    self._printer.status.battery = int(float(last.native_value))
                except (TypeError, ValueError):
                    pass

    @property
    def native_value(self) -> int | None:
        return self._printer.status.battery
