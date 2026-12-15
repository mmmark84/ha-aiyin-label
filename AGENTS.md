# AGENTS.md — context for coding agents

Read this first. It is the hand-off from the session that created this repo.

## Goal

Print labels on a cheap BLE thermal label printer from Home Assistant without a phone:
text or an image (paste from Paint, upload, or sent by an AI agent) → print.
The printer is switched on/off by its own button; it must "just work" when on.

Owner: Mark (`mmmark84`), embedded developer. Communicate in **English**, be direct and concise,
prefer a real fix over workarounds. Pushing to `main` is fine.

## Hardware

- Printer: **AiYin D11s**, sold by Action (NL) as "Fichero Label Printer". Firmware 2.4.6.
  - BLE name `FICHERO_5836_BLE`, BLE MAC `C9:48:8A:56:FA:60` (Mark's unit).
  - Head: 96 px wide (12 bytes/row), 203 dpi (8 dots/mm). Default label 14 × 30 mm → 240 rows.
- BLE proxy: ESPHome `gatewayblelock` (Olimex ESP32-POE-ISO, Ethernet, ESPHome 2026.11.2, esp-idf).
  `bluetooth_proxy: active: true`, `connection_slots: 2`, `esp32_ble.max_connections: 3`
  (third slot is a `ble_client` for a garden-gate lock). Printer is seen there at about −77 dBm.
- Mark also has 3 Shelly 2PM BLE scanners in HA. They are **advertisement-only** (no GATT) and
  cannot be used to print. More ESPHome proxies may be added later (office); HA picks the best
  connectable proxy automatically.

## Protocol (from github.com/0xMH/fichero-printer, docs/PROTOCOL.md)

- Service `000018f0-…`, write char `2af1`, notify char `2af0` (three other equivalent services exist:
  `ff00`, `e7810a71-…`, `49535343-…`).
- Print sequence:
  1. `10 FF 10 00 nn`: density 0–2 → "OK"
  2. `10 FF 84 00`: paper type gap → "OK"
  3. `00` × 12: wake
  4. `10 FF FE 01`: enable (AiYin-specific; the Lujiang variant `10 FF F1 03` prints nothing on the D11s)
  5. `1D 76 30 00 0C 00 yL yH` + 1-bit rows, MSB first, 1 = black (ESC/POS GS v 0)
  6. `1D 0C`: form feed
  7. `10 FF FE 45`: stop → wait for `0xAA` or "OK" (≤60 s)
  - For copies, repeat steps 2–7.
- Info: `10 FF 50 F1` battery `[status, percent]`, `10 FF 40` status bitmask (00 = ready),
  `10 FF 70` all info (pipe-delimited), `10 FF 20 F0/F1/F2` model/fw/serial.

## Architecture

```
custom_components/aiyin_label/
  manifest.json      bluetooth matcher local_name FICHERO*, deps http/frontend/panel_custom/websocket_api
  __init__.py        aiyin_label.print action, static path + sidebar panel, WS `aiyin_label/printers`
  config_flow.py     bluetooth discovery | pick nearby device or type MAC; options flow (start margin)
  printer.py         connection per job via HA bluetooth (proxies), status/battery read, chunked writes, ack wait
  entity.py sensor.py binary_sensor.py button.py   battery, labels empty, cover, charging, refresh button
  render.py          PIL: text/image → 96 px 1-bit raster (contain, dither, rotate)
  brand/             icon.png (256) + icon@2x.png (512), supplied by Mark; source/licence not recorded
  frontend/aiyin-label-panel.js   vanilla web component, sidebar "Label printer"
```

- The panel renders the final 1-bit bitmap **in the browser** (WYSIWYG), then calls
  `aiyin_label.print` with `image_base64` + `config_entry_id`. The server then only fits
  (identity), dithers (no-op on 1-bit) and rotates.
- Orientation: landscape design = `length_px × 96`, rotated 90° (or 270° when flipped) onto the head.
  Portrait = `96 × length_px`, rotate 0/180.
- Connection only lives for the duration of a print (frees the proxy slot, the phone app can still connect).
- Installed via the HA Marketplace (built-in HACS since 2026.11) → "Add from link". The repo must stay
  **public** (HACS does not support private repos). Without a GitHub release HACS shows a commit hash.
- Releasing: add a `## v0.x.y` section to `CHANGELOG.md` (plain user-facing text; it becomes the release
  notes shown in the HA update dialog, and the workflow fails without it), bump `manifest.json` `version` + `const.VERSION` together, commit, then
  `git push origin main`, and after that `git tag -a v0.x.y -m v0.x.y && git push origin v0.x.y`
  (push the tag separately: pushed together with the commit, the workflow did not start). The workflow
  `.github/workflows/release.yml` publishes the GitHub release from the tag (it fails if the tag
  and the manifest version differ). A tag alone is not enough for HACS; the release is.
- All user-facing text is English (`strings.json`, `en.json`, services, panel); `nl.json` is the Dutch translation.

## Status (v0.1.4)

- 2026-12-15: installed via the Marketplace, printer added by MAC, and a text label printed correctly
  from the panel through the `gatewayblelock` proxy with default settings (chunk delay 15 ms, ack received).
- Image printing from the panel is not tested yet.
- If the printer is on but HA reports it as not seen: a phone that still has the printer bonded in its
  Bluetooth settings probably holds the connection, so the printer stops advertising. Mark removed that bond.
  Not proven as the cause; an idle sleep in the firmware is the other candidate.

## Print position (researched 2026-12-15)

- The printer leaves the leading edge of each label blank and a full 240-row raster runs off the trailing
  end. Not fixable by protocol as far as known: the reference project sends the same 240 rows with no offset,
  documents no offset/margin/back-feed command (`1F 11 11 nn` reverse feed gets no response on the D11s), and
  its issue #3 reports the same symptom (leading white estimated at ~1 mm there) with the workaround of
  designing at 224 px. Hence `start_margin_mm`. `docs/calibration_240x96.png` is a mm ruler to measure it
  (print with margin 0, Threshold).
- `10 FF 03` forces a gap-sensor calibration (issue #12; power-cycle afterwards, leaves the paper in an odd
  position for a label or two). It is for broken gap detection, not for print offset. Paper type `10 FF 84 02`
  (continuous) is what breaks gap detection; do not send it casually.
- 1 px vertical lines print lighter than horizontal ones (head heat ramp, issue #11); use 2 px.

## v0.2.0 (2026-12-15), NOT yet run in HA when written

- Start margin is a per-printer option (`CONF_START_MARGIN`, default 1.8 mm, Mark's choice after the ruler
  print). The panel gets it from the WS command and sends it with each print; the action falls back to it.
- Status/battery are read at the start and end of every print and by the refresh button. Parsing is from the
  protocol doc only: status = exactly 1 byte bitmask, battery = exactly 2 bytes `[status, percent]`; other
  shapes are ignored. Verify against the "Status reply"/"Battery reply" debug lines. A wrong parse could
  refuse prints (cover open / labels empty / overheated checks in `print_raster`).
- The `brand/` folder relies on HA serving local brand images for custom integrations (2026.3+); not verified.

## Known gaps / TODO

1. Verify the BLE flow through the ESPHome proxy: MTU/chunk size (`client.mtu_size - 3`, capped 20–200),
   write-without-response reliability, `chunk_delay_ms` default (15), and that the final ack
   (`0xAA` / "OK") actually arrives on `2af0`. Adjust the ack detection to the real RX bytes from the debug log.
2. Check the HA APIs used against the installed HA version: `StaticPathConfig`,
   `hass.http.async_register_static_paths`, `panel_custom.async_register_panel`, `frontend.DATA_PANELS`,
   `frontend.async_remove_panel`.
3. `translations/en.json` is currently a copy of the Dutch `strings.json`. Make en.json English and keep nl.json Dutch.
4. `hacs.json` `homeassistant` minimum (2025.1.0) is a guess. Set it to what is actually required.
5. Nice to have: battery sensor (`10 FF 50 F1`), printer status before printing (`10 FF 40`: paper out / lid open),
   a paper-type option (gap / black mark / continuous), a panel option for which printer is the default,
   and a dashboard card variant of the panel.
6. Optional: brand icon (submit to home-assistant/brands) for a nicer UI.

## Legal / naming

Keep the repo generic ("AiYin"). Mention Fichero only to say which device is supported (README, BLE matcher).
Do not use any vendor logos, app code or firmware. Keep the "unofficial, not affiliated" disclaimer in the README.
