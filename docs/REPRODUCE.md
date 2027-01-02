# Repeating the measurements of the thesis

Versions, settings, pins and prices stand in Appendices B and C of the thesis. This page names the program and the data behind each main measurement.

| Measurement | Program | Data and settings |
|---|---|---|
| Software tests | `tools/ops/test_backend_fast.ps1` | builds its own test database and discards it |
| Person detector, first and later recordings | [`docs/benchmarks/person-detection-boxes-2027-01-02/score.py`](benchmarks/person-detection-boxes-2027-01-02/README.md) | boxes and detections are in the folder; no picture is needed |
| Rules and scripts of the later recordings | [`docs/benchmarks/person-detection-later-recordings-2026-12-29`](benchmarks/person-detection-later-recordings-2026-12-29/README.md) | one picture every 30 s; own recordings needed |
| Inference engines | `tools/benchmarks/benchmark_vision_engines.py` | made-up input, the same for all engines |
| Re-identification engines | `tools/benchmarks/reid_audit.py` | a folder with own camera pictures |
| Face engines | `firmware/tools/eval_face_models.py` | own enrolled pictures, each compared with the others |
| Equipment detector, version 8 | `tools/vision_train/colab_train_lab_v8.ipynb` | own photographs with boxes; Colab T4 |
| Portal assistant, 52 questions | `tools/assistant_eval/older_52.jsonl`, `run_eval.py`, `score.py` | invented laboratory from `fixture.py` |
| Knowledge assistant, 13 questions | `tools/knowledge/eval_questions.json` | the knowledge base of this repository |
| Speed of local language models | `tools/benchmarks/smolmaxxing_x86/bench_ollama.py` | `golden_set.json`, cameras off |
| Run without Internet | `tools/offline/offline_check.py --minutes 30` | 13 checks a minute, Internet switched off |
| Final laboratory session | `reports/final-giu-lab-evidence-2026-11-24/tables` | measured values of the cameras, robots, PCs and portal |

The first comparison of twelve person detectors and the tracker comparison are described with method and results in
[CV_BENCHMARK_2026-10-26.md](CV_BENCHMARK_2026-10-26.md); the programs of these two are not in this repository.
Camera pictures, recordings and face pictures show people and are not published.
