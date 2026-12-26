---
title: "Run the Tailscale robot window"
type: how-to
audience: developer
---
# Run the Tailscale robot window

This checklist finishes the four proofs that need the robot powered on and a person in the room: the leased-port switch, a spoken wake test, the phone-hotspot repeat and the dashboard link. It takes about 30 minutes. Only the deploy session copies files to the robot; everyone else reads.

## Before you start

- The robot is powered on and on home Wi-Fi.
- The robot's node key expired once, so it shows "Logged out" in `tailscale status`. Step 1 fixes that and step 2 stops it happening again.
- Reachy `main` is on the robot: `bash scripts/robot-drift.sh` prints "robot matches the repo".
- Home has the robot's gateway entry, with control, vision and voice ports from 62900 to 62999.

## Steps

1. **Owner: make an auth key.** In the Tailscale admin console, create a one-time key that is tagged `tag:robot`. Save it to a mode 600 file named `ts.key` in `~/maipai-kit/` on the robot. Never paste the key in chat or a command line.
2. **Owner: turn off key expiry.** In the same console, open the `reachy-mini` machine and disable key expiry, so the leased ports do not stop after about 180 days.
3. **Join the tailnet.** On the robot, run `sudo -n maipai-system tailscale-up ~/maipai-kit/ts.key`, then `tailscale status`. You should see the robot online with `tag:robot`. Delete `ts.key` afterward.
4. **Promote the leased pairing.** Run `home_pair.py --promote --address <hub tailnet address> --control-port 62903`, then restart the Agent. The old token and `agent.env` stay as `.bak` files; copying them back undoes this step.
5. **Run the four checks.**
   - `hub-endpoints.json` is cached, with voice port 62905 and vision port 62904.
   - The Agent log says "Home voice client is up (paired)" with the control port 62903 in `AGENT_HOME_URL`.
   - A WebSocket upgrade to port 62905 with the session cookie returns 101.
   - Port 3000 on the hub still times out from the robot.
6. **Owner: spoken wake test.** Stand about 1 m from the robot and say "Hey Reachy", wait for the chime, then ask "What time is it?" Repeat once if nothing answers in 5 seconds. Read the Agent log and Home's turn trace for the time from wake to first audio.
7. **Owner: phone-hotspot repeat.** Turn on Personal Hotspot and keep that screen open. Drop home Wi-Fi on the robot, confirm it joins the hotspot, still reaches the hub (a Tailscale ping answers) and answers one spoken question. Then put it back on home Wi-Fi.
8. **Check the dashboard link.** In Home, open the robot's page and follow the dashboard link. It should open the robot's dashboard on its Tailscale address.
9. **Record the result.** Add the numbers to [the proof page](../../design/robot-net-proof-2026-12-25.md) and land them.

## Root helper v4 (owner only)

The helper v4 adds `ssh-keys-only`, and installing it needs the `pollen` password typed by the owner. No session may try another way. After it is installed, set `AGENT_SSH_KEYS_ONLY=1` in `agent.env` only on the owner's word. Two keys reach the robot today (comments `reachy-mini` and `claude-stadium`). If both are lost, the way back is USB boot mode on the Compute Module.

## If something fails

Restore the `.bak` token and `agent.env`, restart the Agent and run `bash scripts/robot-drift.sh`. The robot goes back to its home-network pairing and keeps working.

## Where to read more

- [Tailscale proof page](../../design/robot-net-proof-2026-12-25.md)
- [Set up a computer to manage the robot](setup.md)
- [How the robot handles several Wi-Fi networks](wifi.md)
