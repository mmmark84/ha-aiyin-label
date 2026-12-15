# AiYin BLE label printer for Home Assistant

Unofficial Home Assistant integration for cheap AiYin-based Bluetooth LE thermal label printers.
Tested with the **D11s** (12 mm head, 96 px @ 203 dpi), which is sold among others under the *Fichero* name.

> Not affiliated with, endorsed by or connected to AiYin, Action or any printer brand.
> Protocol details are based on the public reverse-engineering work in [0xMH/fichero-printer](https://github.com/0xMH/fichero-printer).

## Features

- Connects through Home Assistant's Bluetooth stack, so it works through **any ESPHome Bluetooth proxy with active connections** — Home Assistant picks the proxy closest to the printer.
- Connects only while printing; the printer can be switched on/off freely.
- **Sidebar panel "Label printer"**: type text or drag/paste an image (Ctrl+V straight from Paint), live 1-bit preview, print.
- `aiyin_label.print` action for automations, scripts and AI agents (text, base64 image or file path).
- Auto-discovery of printers advertising as `FICHERO*`; any other printer can be added by picking it from the nearby-devices list or entering its MAC address.

## Requirements

- An ESPHome Bluetooth proxy with `active: true` (or a local BLE adapter) in range. Shelly devices only proxy advertisements and **cannot** be used to print.

## Installation

Marketplace (HACS) → *Add from link* → `https://github.com/mmmark84/ha-aiyin-label` → install → restart Home Assistant.

Then switch the printer on: it is discovered automatically, or add it via *Settings → Devices & services → Add integration → AiYin BLE label printer*.

## Action

```yaml
action: aiyin_label.print
data:
  text: "Garage\nM4 screws"
```

| Field | Default | Description |
|---|---|---|
| `text` / `image_base64` / `image_path` | – | Content (one of them) |
| `length_mm` | 30 | Label length |
| `start_margin_mm` | 2 | Strip at the start of the label the printer cannot reach; the design is fitted into the rest |
| `rotate` | 90 | 90/270 = landscape design (length × 12 mm), 0/180 = portrait |
| `density` | 1 | 0 light, 1 normal, 2 dark |
| `copies` | 1 | |
| `font_size` | auto | Text only |
| `config_entry_id` / `address` | – | Only needed with multiple printers |
| `chunk_delay_ms` | 15 | Delay between BLE writes; raise if prints get cut off |

## Debugging

```yaml
logger:
  logs:
    custom_components.aiyin_label: debug
```
