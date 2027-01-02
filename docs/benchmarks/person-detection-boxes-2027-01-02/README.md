# Person detection: boxes and detections

`python score.py` computes all results below again. It needs only Python and the two data files.

- `first.json`: 122 pictures of camera 1 from the recordings that also served to choose the detector, one every 75 s.
- `later.json`: 74 pictures of both cameras from two later days, one every 30 s.
- Each picture holds the boxes of every labelling and the stored detections of YOLO26s (544 x 960, confidence 0.35), as left edge, top edge, width and height in a picture of 960 x 540 pixels. A detection has its confidence in front.

The pictures show people and are not published. The files hold no names.

| Set | Boxes | Found | Recall | Precision | Number of people exact / within one |
|---|---|---|---|---|---|
| first | drawn by hand | 270 of 349 | 0.774 (0.723-0.823) | 0.785 (0.738-0.832) | 101 / 122 of 122 |
| first | proposed and checked | 328 of 351 | 0.934 (0.907-0.960) | 0.953 (0.931-0.974) | 99 / 122 of 122 |
| later | drawn by hand | 155 of 218 | 0.711 (0.651-0.778) | 0.767 (0.691-0.843) | 48 / 74 of 74 |
| later | drawn by hand again | 145 of 220 | 0.659 (0.588-0.732) | 0.718 (0.647-0.789) | 50 / 74 of 74 |
| later | proposed and checked | 181 of 224 | 0.808 (0.743-0.873) | 0.896 (0.846-0.944) | 46 / 74 of 74 |

"Drawn by hand" means that the author drew every box without seeing the detections. "Proposed and checked" means that
YOLOX-S and YOLO26s proposed 642 boxes and the author went through all 196 pictures, kept 560 boxes, removed 82 and drew
15 new ones, in a median of 1.6 s per picture. YOLO26s is the detector under test, so this labelling favours it.
All labellings are reported.
