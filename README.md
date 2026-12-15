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
| `start_margin_mm` | printer setting | Strip at the start of the label the printer cannot reach; the design is fitted into the rest |
| `rotate` | 90 | 90/270 = landscape design (length × 12 mm), 0/180 = portrait |
| `density` | 1 | 0 light, 1 normal, 2 dark |
| `copies` | 1 | |
| `font_size` | auto | Text only |
| `config_entry_id` / `address` | – | Only needed with multiple printers |
| `chunk_delay_ms` | 15 | Delay between BLE writes; raise if prints get cut off |

## Printing by voice or chat (Assist)

Both options need the printer to be switched on. A failed print is reported back in the conversation.

### Without AI: a fixed phrase

Works with Home Assistant's built-in Assist. Create an automation (*Settings → Automations → Create → Edit in YAML*):

```yaml
alias: Print label by voice
triggers:
  - trigger: conversation
    command:
      - "print [a] label [with] {text}"
      - "label {text}"
actions:
  - action: aiyin_label.print
    data:
      text: "{{ trigger.slots.text }}"
  - set_conversation_response: "Printing label {{ trigger.slots.text }}"
```

"Print label M4 screws" prints exactly "M4 screws": one line, no rephrasing.

### With an AI agent: a description

For requests like "make a label for the box with the Christmas lights". This needs an LLM conversation agent
(Anthropic, OpenAI, Google, Ollama, …) selected in your voice assistant, with control of Home Assistant enabled.
The agent cannot call the print action directly, but it can run scripts that are exposed to it.
Create a script (*Settings → Automations → Scripts → Create → Edit in YAML*):

```yaml
alias: Print label
description: >-
  Prints a small sticker label of about 28 x 12 mm. Keep the text short:
  1 to 3 lines of at most about 12 characters each. Text is scaled to fit.
fields:
  text:
    description: Label text. Use a line break between lines.
    required: true
    selector:
      text:
        multiline: true
  copies:
    description: Number of labels
    default: 1
    selector:
      number:
        min: 1
        max: 10
sequence:
  - action: aiyin_label.print
    data:
      text: "{{ text }}"
      copies: "{{ copies | default(1) }}"
```

Then expose the script under *Settings → Voice assistants → Expose*. The script description is what tells the
agent how much fits on a label.

## Printer settings, battery and status

- **Start margin** (default 1.8 mm) is a setting per printer: *Settings → Devices & services → AiYin BLE label printer → Configure*. The printer cannot print on the first bit of each label; designs are fitted into the rest. The panel shows the resulting printable area in pixels (226 × 96 for a 30 mm label), which is the image size that prints pixel for pixel. [docs/calibration_240x96.png](docs/calibration_240x96.png) is a millimetre ruler to measure it: print it with the margin set to 0. [docs/ruler_226x96.png](docs/ruler_226x96.png) is the same ruler at the default printable size, to check the result against a real ruler.
- Each printer has a **battery** sensor and **labels empty**, **cover** and **charging** sensors. The integration only connects while printing, so these are updated on every print and when you press the **Refresh status** button; they do not update by themselves.
- A print is refused with a clear message when the cover is open or the labels have run out.

## Debugging

```yaml
logger:
  logs:
    custom_components.aiyin_label: debug
```
