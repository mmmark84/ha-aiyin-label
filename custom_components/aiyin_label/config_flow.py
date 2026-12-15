"""Config flow: Bluetooth discovery, pick from nearby devices, or enter a MAC address."""

from __future__ import annotations

import re
from typing import Any

import voluptuous as vol
from homeassistant.components.bluetooth import (
    BluetoothServiceInfoBleak,
    async_discovered_service_info,
)
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_ADDRESS, CONF_NAME

from homeassistant.core import callback
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .const import CONF_START_MARGIN, DEFAULT_START_MARGIN_MM, DOMAIN

MANUAL = "manual"


def _normalize_mac(value: str) -> str | None:
    """Accept AA:BB:CC:DD:EE:FF, AA-BB-..., or AABBCCDDEEFF; return canonical form or None."""
    raw = re.sub(r"[^0-9A-Fa-f]", "", value).upper()
    if len(raw) != 12 or not re.fullmatch(r"[0-9A-Fa-f:\-. ]+", value.strip()):
        return None
    return ":".join(raw[i : i + 2] for i in range(0, 12, 2))


class AiyinLabelConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._discovery: BluetoothServiceInfoBleak | None = None

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return AiyinLabelOptionsFlow()

    async def _create(self, address: str, name: str | None) -> ConfigFlowResult:
        address = address.upper()
        await self.async_set_unique_id(address)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(
            title=name or f"Label printer {address}",
            data={CONF_ADDRESS: address},
        )

    # --- automatic discovery (manifest matcher) ---
    async def async_step_bluetooth(
        self, discovery_info: BluetoothServiceInfoBleak
    ) -> ConfigFlowResult:
        await self.async_set_unique_id(discovery_info.address.upper())
        self._abort_if_unique_id_configured()
        self._discovery = discovery_info
        self.context["title_placeholders"] = {"name": discovery_info.name}
        return await self.async_step_bluetooth_confirm()

    async def async_step_bluetooth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        assert self._discovery
        if user_input is not None:
            return await self._create(self._discovery.address, self._discovery.name)
        self._set_confirm_only()
        return self.async_show_form(
            step_id="bluetooth_confirm",
            description_placeholders={"name": self._discovery.name},
        )

    # --- manual: pick a nearby connectable device or type a MAC ---
    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            choice = user_input[CONF_ADDRESS].strip()
            if choice == MANUAL:
                return await self.async_step_manual()
            address = _normalize_mac(choice)
            if address:
                info = next(
                    (
                        i
                        for i in async_discovered_service_info(self.hass, connectable=True)
                        if i.address.upper() == address
                    ),
                    None,
                )
                return await self._create(address, info.name if info else None)
            errors[CONF_ADDRESS] = "invalid_mac"

        configured = self._async_current_ids(include_ignore=False)
        devices = sorted(
            (
                i
                for i in async_discovered_service_info(self.hass, connectable=True)
                if i.address.upper() not in configured and i.name and i.name != i.address
            ),
            key=lambda i: (-i.rssi),
        )
        options = [SelectOptionDict(value=MANUAL, label="Enter MAC address manually")]
        options += [
            SelectOptionDict(
                value=i.address.upper(), label=f"{i.name} ({i.address}, {i.rssi} dBm)"
            )
            for i in devices
        ]
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_ADDRESS): SelectSelector(
                        SelectSelectorConfig(
                            options=options,
                            mode=SelectSelectorMode.DROPDOWN,
                            custom_value=True,
                            translation_key="device",
                        )
                    )
                }
            ),
            errors=errors,
        )

    async def async_step_manual(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            address = _normalize_mac(user_input[CONF_ADDRESS])
            if address:
                return await self._create(address, user_input.get(CONF_NAME))
            errors[CONF_ADDRESS] = "invalid_mac"
        return self.async_show_form(
            step_id="manual",
            data_schema=vol.Schema(
                {vol.Required(CONF_ADDRESS): str, vol.Optional(CONF_NAME): str}
            ),
            errors=errors,
        )


class AiyinLabelOptionsFlow(OptionsFlow):
    """Per-printer settings."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        current = self.config_entry.options.get(CONF_START_MARGIN, DEFAULT_START_MARGIN_MM)
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_START_MARGIN, default=current): NumberSelector(
                        NumberSelectorConfig(
                            min=0,
                            max=10,
                            step=0.1,
                            unit_of_measurement="mm",
                            mode=NumberSelectorMode.BOX,
                        )
                    )
                }
            ),
        )
