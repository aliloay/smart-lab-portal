# Person detection on later recordings (29 December 2026)

The detector of the camera service (YOLO26s, 544 x 960, confidence 0.35) was tested on recordings that had played no
part in its choice. The benchmark of 26 October ([CV_BENCHMARK_2026-10-26.md](../../CV_BENCHMARK_2026-10-26.md)) had
used the same pictures to choose the detector and to report it.

The pictures, the boxes and the recordings show people and are not in this repository. This folder holds the rules, the
scripts as they were run and the results.

## Rules, written before the first box was drawn
- All recordings of 17 and 24 November 2026, both cameras, one picture every 30 s: 74 pictures. None was taken out.
- The detections were computed and stored first. The labelling tool does not show them.
- The author drew one box around the visible part of every person. "Partly hidden" marks people covered by something.
- A detection is right if its overlap (intersection over union) with a box is at least 0.5; each box is used once.
- The interval is a 95 % bootstrap over 21 blocks of up to two minutes, because neighbouring pictures show the same people.
- The result is reported whatever it is.

After the first result, and before any second box was drawn, a second drawing was added: all 74 pictures again, in a new
random order, with the stricter rule that all four edges touch the outermost visible points of the person. The author knew
the first result. Both results are reported, with the agreement of the two drawings.

## Results
| | First drawing | Second drawing |
|---|---|---|
| People | 218 | 220 |
| Found / missed / extra | 155 / 63 / 47 | 145 / 75 / 57 |
| Recall | 0.711 (0.651-0.778) | 0.659 (0.588-0.732) |
| Precision | 0.767 (0.691-0.843) | 0.718 (0.647-0.789) |
| Recall, camera 1 / camera 2 | 0.648 / 0.770 | 0.607 / 0.708 |
| Recall, partly hidden | 14 of 30 (0.467) | 54 of 111 (0.486) |
| Time per picture (median) | 6.0 s | 7.5 s |

Agreement of the two drawings: at an overlap of 0.5, 166 boxes agree (218 and 220 were drawn). The median overlap of the
paired boxes is 0.635. The strict count therefore measures the drawing as well as the detector.

## Computed after the results were known
These figures explain the results and do not replace them.

| Overlap limit | First drawing: recall / precision | Second drawing: recall / precision |
|---|---|---|
| 0.1 | 0.890 / 0.960 | 0.886 / 0.965 |
| 0.3 | 0.835 / 0.901 | 0.859 / 0.936 |
| **0.5 (rule)** | **0.711 / 0.767** | **0.659 / 0.718** |
| 0.7 | 0.321 / 0.347 | 0.295 / 0.322 |

No detection was near 21 of the 63 people missed in the first drawing and 20 of the 75 in the second (overlap below 0.1).
In both drawings one of the 202 detections was near no person.

## Limits
- One person drew all boxes, twice on the same day. A second person has not labelled the pictures.
- Two days in one room; the cameras stood where they always stand.
- The figures are for single pictures. The tracker and the names were not part of this test.
