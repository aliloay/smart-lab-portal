# Reusables Node (NFC check-out bin with servo lid)

Firmware: [`firmware/SmartLab_Reusable_Bin_Modular/`](../../firmware/SmartLab_Reusable_Bin_Modular/) (0.13.4, also on the board). The older single-file version in [`firmware/SmartLab_Reusable_Bin/`](../../firmware/SmartLab_Reusable_Bin/) is kept for reference and must not be flashed · enclosure: floor dock, [`tools/cad/release_2026-10-25/4_ReusableBinDock`](../../tools/cad/release_2026-10-25/) · device `REUSE_BIN_1`.

![Reusables Node: dock and bin (render of the CAD and the bin outline from its design)](../media/hardware/reusables_node_render.png)

## Role

Shared equipment (tools, meters, kits) is kept in a bin whose lid opens on an NFC tap. A take starts in the portal and a return with a scan at the bin. The servo opens the lid, the scale compares the mass before and after, and the portal records what was taken or returned; overdue items raise an alert (workflow **17 Reusable item overdue**).

## Components and pins (`src/config.h` of the modular firmware)

| Part | Interface | ESP32 pins |
|---|---|---|
| PN532 NFC reader | its own I²C bus, address 0x24 | SDA 18, SCL 19 |
| 16×2 LCD | I²C | SDA 21, SCL 22 |
| MG996R servo (pulls the lid open with a fishing line) | PWM, powered from the 5 V branch rail | GPIO 25 |
| Lid reed switch | input | GPIO 27 |
| Load cell + HX711 (bin contents check) | 2-wire | DT 32, SCK 33 |

Endpoints: `POST /api/reusable/scan` (tag read), `/api/reusable/complete` (return finished), `/api/reusable/checkout-complete` (take finished) `/api/reusable/weight-change` (mass changed) and `/api/reusable/lid` (lid opened or closed by hand).

## Status

| Item | Status |
|---|---|
| Firmware and portal flow | In use; version on the board `reuse-mod-0.13.4` |
| Between requests | The lid stays closed. If it is opened by hand, the display and the portal show an alarm until it is closed. Every change of weight is shown at once with the items that fit it; if two sets fit equally well, both are named |
| Bench | 104 g reference read 104.0 g; six of six take and return cycles right (November 2026) |
| Wrong item | A take or return is checked by mass. On 29 Dec 2026 two of two wrong takes and two of two scans without an item in the bin were reported. Items of one kind cannot be told apart by mass |
| Lid | The servo pulls the lid with a fishing line: 24 degrees in 0.9 s, one movement. The first cord probably stretched and let the lid jump. The line must stay just straight when the lid is closed |
| Supply | Motor and display share one 5 V branch: 5.04 V at rest, 4.85 V while the motor moves. The display fades slightly while the lid opens and stays readable |
| Open | Servo current not measured; several users at the same time not tested |
