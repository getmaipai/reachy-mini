---
title: "Run the robot perception benches"
type: how-to
audience: developer
---
Two checks need the robot and a person. Each fails until it has a real measurement in `docs/design/results/`, and each takes one command.

## Before you start

- Wake the robot and leave the chat app running.
- Use the robot only when its owner says so.

## Measure the headroom (PERCEPT-03)

1. Run `MAIPAI_ROBOT_BENCH=1 bash scripts/verify.sh robot-detect-bench`.
2. The robot downloads YOLOX nano to its scratch folder and times it for 30 seconds on one core.
3. It passes at 3 frames a second or more with no dropped movement frames.

## Record the attention story (PERCEPT-42)

This one can pass only after the robot can find screens, pets and movement, which follows the headroom result.

1. Put a television on the robot's left and have a person and a pet (or a pet video on a phone) ready.
2. Run `MAIPAI_ROBOT_STORY=1 bash scripts/verify.sh robot-attention-story`.
3. Follow each line it prints. It reads the head 8 seconds after each one.

## After a run

Commit the file in `docs/design/results/`, then run the same command without the variable to see the verdict again.
