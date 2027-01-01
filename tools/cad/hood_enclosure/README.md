# Front plate of the reusable bin (designed 29 December 2026; given to a print shop, not fitted yet)

One part that stands on the printed dock: the curve of the base goes up, the LCD is at the top, the NFC reader below it
behind a 1.5 mm skin, and the top strip follows the curve over the side of the wire box and hides the wires.

- `gen_cover.py` reads the printed parts (`../dock_enclosure`, `../bin_enclosure`, `../door_enclosure`) and writes `params.json`.
- `build.ps1 cover | refs | assembly` builds the part, the reference blocks and the assembly with the overlap check in SolidWorks.
- `stl_probe.py` measures the walls in the finished STL.

Checked on 29 December: 0 overlaps with the tray, pedal cover, wire box, lid, bin and boards; closed STL; NFC skin 1.5 mm.

Mounting: two lugs stand on the flat corners of the box's curved side, beside the lid (two M3 screws in drilled holes, or
glue). The lid stays free: take its four screws out and slide it 14 mm away from the bin.

Print: upside down (flat top on the bed), support in the LCD window. LCD: 4 screws M2.5; NFC reader: 4 screws M2.5.

Bin size from the owner's ruler photos of 29 December (read to about 2 mm): just under the lid about 185 mm wide and 151 mm
deep (182 x 144 mm at the base), lower edge of the lid 225 to 233 mm above the table. The plate ends at 214 mm and keeps at
least 2.9 mm of air to the bin even if all the extra depth lies in front. The file to print is `out/BinDock_FrontCover_v3_214mm.STL`.
