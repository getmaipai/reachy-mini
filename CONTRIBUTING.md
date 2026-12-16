# Contributing

Thanks for looking at MaiPai for Reachy Mini. This page is short; the rules that bind every change are in [AGENTS.md](AGENTS.md).

## What the rules say

- No dependency on any other MaiPai repo except the pinned `maipai-bot-host` package: no submodule, no runtime call, never Home.
- Shared host code lives in commons `bot-host`. Fix it there once; do not copy it here.
- Every feature has a body half and a brain half. A missing brain half hides the feature.
- Every error message says what went wrong and what to do.
- No em dashes and no filler words.
- Run `bash scripts/install-hooks.sh` once per clone, then `bash scripts/check.sh` before you finish. It must end with "check: ALL PASSED".
- Contributions are under the repository license. Never commit keys, real addresses or names. Examples use 192.0.2.x and example.com.

## Pull requests

Open an issue first and say what you want to change. Keep one logical change per commit.

## Report a bug

1. Run `reachy-mini check` and read the output.
2. If it still fails, open an issue with the bug report form and paste the output. Never paste a token, a Wi-Fi password or the pairing code.

For a security problem, do not open a public issue with details. Follow [SECURITY.md](SECURITY.md).

## Propose a feature

Open an issue with the feature request form. Say what you want the robot to do and why.

## Conduct

Be kind. See the [code of conduct](CODE_OF_CONDUCT.md).
