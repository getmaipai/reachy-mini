# Check this project yourself

Copy the prompt below into your own AI coding assistant, with this repository open. It asks the assistant to read the files that decide what the robot and the host can reach, and to report only what it can show. Bot-owned page: add this robot's own files to the lists.

```text
You are reviewing the open-source repository "MaiPai for Reachy Mini" (a host program for a robot). Claims to test: (1) nothing in the robot or the host contacts a server the owner did not choose; (2) updates are signed and a bad or older image is refused; (3) the settings page cannot be used by someone else on the network without a token.

Read these files and quote the lines that decide each answer. Say "not found" or "not sure" where that is true; do not guess.

Network and outbound calls:
- host/maipai_body/ (search for "0.0.0.0", "lan", "listen", "http://" and "https://")
- host/pyproject.toml (the dependencies, and the pinned maipai-bot-host tag)

Update path:
- `maipai_bot_host/host_update.py` in getmaipai/commons (the pinned version), tested here by host/tests/test_host_update_channel.py

Host sign-in:
- the settings server and its local-only guard (who counts as local, the token, the Host check, the lockout)

Also run: bash scripts/check.sh and read every line it prints.

Report: for each claim, "supported", "not supported" or "cannot tell", the file and line that decide it, and anything you found that the project does not state.
```
