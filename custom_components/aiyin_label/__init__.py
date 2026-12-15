"""AiYin-based BLE label printers (e.g. D11s) via Home Assistant Bluetooth proxies."""

from __future__ import annotations

from pathlib import Path

import voluptuous as vol
from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
import homeassistant.helpers.config_validation as cv

from .const import DATA_PRINTERS, DOMAIN, DOTS_PER_MM, PANEL_URL_PATH, STATIC_URL, VERSION
from .printer import AiyinPrinter
from .render import render

SERVICE_PRINT = "print"
DATA_STATIC = "static_registered"
DATA_WS = "ws_registered"

PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR, Platform.BUTTON]

PRINT_SCHEMA = vol.Schema(
    {
        vol.Optional("config_entry_id"): cv.string,
        vol.Optional("address"): cv.string,
        vol.Exclusive("text", "content"): cv.string,
        vol.Exclusive("image_path", "content"): cv.string,
        vol.Exclusive("image_base64", "content"): cv.string,
        vol.Optional("copies", default=1): vol.All(vol.Coerce(int), vol.Range(1, 50)),
        vol.Optional("density", default=1): vol.All(vol.Coerce(int), vol.Range(0, 2)),
        vol.Optional("length_mm", default=30): vol.All(vol.Coerce(float), vol.Range(5, 200)),
        vol.Optional("start_margin_mm"): vol.All(vol.Coerce(float), vol.Range(0, 10)),
        vol.Optional("rotate", default=90): vol.All(vol.Coerce(int), vol.In([0, 90, 180, 270])),
        vol.Optional("font_size"): vol.All(vol.Coerce(int), vol.Range(6, 200)),
        vol.Optional("chunk_delay_ms", default=15): vol.All(vol.Coerce(int), vol.Range(0, 500)),
    }
)


def _pick_printer(hass: HomeAssistant, data: dict) -> AiyinPrinter:
    printers: dict[str, AiyinPrinter] = hass.data[DOMAIN][DATA_PRINTERS]
    if "config_entry_id" in data:
        printer = printers.get(data["config_entry_id"])
    elif "address" in data:
        addr = data["address"].upper()
        printer = next((p for p in printers.values() if p.address == addr), None)
    elif len(printers) == 1:
        printer = next(iter(printers.values()))
    else:
        raise ServiceValidationError("Multiple printers; specify config_entry_id or address")
    if printer is None:
        raise ServiceValidationError("Unknown printer")
    return printer


async def _handle_print(call: ServiceCall) -> None:
    hass = call.hass
    data = call.data
    if not any(k in data for k in ("text", "image_path", "image_base64")):
        raise ServiceValidationError("Specify text, image_path or image_base64")
    printer = _pick_printer(hass, data)

    path = data.get("image_path")
    if path and not hass.config.is_allowed_path(path):
        raise ServiceValidationError(f"{path} is not in allowlist_external_dirs")

    # Per call, else the printer's own setting. int(x + 0.5) rounds like the panel's Math.round.
    margin = data.get("start_margin_mm", printer.start_margin_mm)
    length_px = max(DOTS_PER_MM, int((data["length_mm"] - margin) * DOTS_PER_MM + 0.5))

    try:
        raster, rows = await hass.async_add_executor_job(
            lambda: render(
                text=data.get("text"),
                image_path=path,
                image_b64=data.get("image_base64"),
                length_px=length_px,
                rotate=data["rotate"],
                font_size=data.get("font_size"),
            )
        )
    except (OSError, ValueError) as err:
        raise HomeAssistantError(f"Could not render label: {err}") from err

    await printer.print_raster(
        raster,
        rows,
        copies=data["copies"],
        density=data["density"],
        chunk_delay=data["chunk_delay_ms"] / 1000,
    )


async def _async_register_panel(hass: HomeAssistant) -> None:
    domain_data = hass.data[DOMAIN]
    if not domain_data.get(DATA_STATIC):
        await hass.http.async_register_static_paths(
            [StaticPathConfig(STATIC_URL, str(Path(__file__).parent / "frontend"), False)]
        )
        domain_data[DATA_STATIC] = True
    if PANEL_URL_PATH not in hass.data.get(frontend.DATA_PANELS, {}):
        await panel_custom.async_register_panel(
            hass,
            webcomponent_name="aiyin-label-panel",
            frontend_url_path=PANEL_URL_PATH,
            module_url=f"{STATIC_URL}/aiyin-label-panel.js?v={VERSION}",
            sidebar_title="Label printer",
            sidebar_icon="mdi:label-outline",
            require_admin=False,
            config={},
        )


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/printers"})
@callback
def _ws_printers(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict
) -> None:
    """Printers and their settings, for the panel."""
    printers: dict[str, AiyinPrinter] = hass.data.get(DOMAIN, {}).get(DATA_PRINTERS, {})
    connection.send_result(
        msg["id"],
        [
            {
                "entry_id": entry_id,
                "title": printer.entry.title,
                "start_margin_mm": printer.start_margin_mm,
            }
            for entry_id, printer in printers.items()
        ],
    )


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    domain_data = hass.data.setdefault(DOMAIN, {DATA_PRINTERS: {}})
    domain_data[DATA_PRINTERS][entry.entry_id] = AiyinPrinter(hass, entry)

    if not hass.services.has_service(DOMAIN, SERVICE_PRINT):
        hass.services.async_register(DOMAIN, SERVICE_PRINT, _handle_print, schema=PRINT_SCHEMA)
    if not domain_data.get(DATA_WS):
        websocket_api.async_register_command(hass, _ws_printers)
        domain_data[DATA_WS] = True
    await _async_register_panel(hass)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    printers = hass.data[DOMAIN][DATA_PRINTERS]
    printers.pop(entry.entry_id, None)
    if not printers:
        hass.services.async_remove(DOMAIN, SERVICE_PRINT)
        frontend.async_remove_panel(hass, PANEL_URL_PATH)
    return True
