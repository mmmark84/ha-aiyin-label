# Changelog

Each `## vX.Y.Z` section below is published as the release notes for that version.

## v0.1.6

- The panel now shows the printable area in pixels below the preview, and warns when an image has a different size and will be rescaled (which blurs fine detail).

## v0.1.5

- New "Start margin" setting (default 2 mm). The printer cannot print on the first couple of millimetres of a label, so the design is now fitted into the part it can reach instead of running off the end.
- The preview shows the whole label, with the unprintable strip in grey.
- The print action has the same setting as `start_margin_mm`.

## v0.1.4

- Clearer error when the printer cannot be reached: it now says whether no Bluetooth adapter sees the printer at all, or only a scanner that cannot make connections.

## v0.1.3

- The sidebar panel and all error messages are now in English.
- New versions are published as releases automatically.

## v0.1.2

- The descriptions of the print action are now in English.

## v0.1.1

- When adding a printer you can type its MAC address directly into the device field.
- The setup dialog is now in English (Dutch is still available as a translation).

## v0.1.0

- First version: print text or images from the sidebar panel or the `aiyin_label.print` action, over Bluetooth through Home Assistant.
