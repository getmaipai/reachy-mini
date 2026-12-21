# Humanism bench

The robot bench measures candidate latency, process CPU share, and added resident memory on Reachy Mini. Its combined run records SoC temperature, microphone drops, control loop lateness, available memory, total memory, and camera formats. Run it only with the MaiPai Agent awake and a duplex conversation open:

```sh
MAIPAI_ROBOT_BENCH=1 bash scripts/verify.sh robot-humanism-bench
```

No model is downloaded by the robot bench, and none is on the robot today. Stage these files from the hub's pinned asset route at `/home/pollen/scratch/maipai-weights/humanism/`: `silero_vad.onnx`, `smart-turn-v3.2-int8.onnx`, `emotiefflib-b0.onnx`, `sface.onnx`, `yunet.onnx`, `sound-tagger.onnx` and `yolox_nano.onnx`. It needs numpy and the pinned `onnxruntime-cm4-xnnpack` package. A missing file is reported as SKIP.

The inputs are zeros, so the numbers cover speed and memory, not accuracy. Say the 10 wake phrases during the 20 minute run, then pass `--wake ok` or `--wake bad`. Results are written to `data-scratch/robot-bench/RESULTS.md` on the robot.
