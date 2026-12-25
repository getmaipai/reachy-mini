# Robot network proof, 2026-12-25

Status: bench note, 2026-12-25. Placement: design, never published. Addresses are examples (100.64.0.1 stands for the hub on the tailnet).

The hub's leased-port gateway and its new pairing route work live, and port 3000 stays closed to the robot. Pairing Reachy over a leased port is not done: Home refused the new device with `robot_password_unrotated`, so the pairing is parked. No voice turn over a leased port was run, and no wake-to-first-audio time exists yet.

## Proven live (robot over Tailscale, 08:35 to 08:50 GMT)

| Check, run from the robot to the hub at 100.64.0.1 | Result |
|---|---|
| Port 3000 | times out after 5.0 s (closed to `tag:robot`) |
| Control port 62903, `GET /api/auth/quick-connect/poll` with a made-up token | 200 `{"status":"expired"}` in 0.14 s |
| Vision port 62904, voice port 62905, `GET /api/voice/duplex` | 404 on vision, 401 on voice (the route exists only on the voice role and needs a token) |
| `tailscale ping` to the hub | 4 ms, direct path |

The gateway process for this robot started at 02:53 EST after Home aaced5799 went live, with the pairing window open for the control port only. Before that change the same request returned 404. Commons `bot-host-v0.89.0` and `spec-v0.1.611` hold the three pairing routes and their guards: exact method and path, only `poll_token` in a query, 4096 byte bodies, 20 requests a minute per port, window closed once Home approves.

## What went wrong

1. The one-time code was accepted and Home approved the pairing, minting a device token.
2. `POST /api/auth/devices/redeem` then returned 403 `robot_password_unrotated`: the new device did not declare `no_vendor_login`, so Home's rotation gate applied.
3. The old `home_pair.py` dropped the one-time token after the refusal. It now saves the token as `reachy-duplex-token.new` first, and `--promote` retries (Reachy 93a12177).
4. The robot is untouched: the old token and `agent.env` are intact, and it still talks to Home over the home network at `https://192.0.2.10:3000`.

## Voice turn

Not proven. The Agent heard a synthetic "Hey Reachy" played from its own speaker once (near miss 0.24 against the 0.6 threshold) and ignored three more voices. A real wake needs a person speaking near the robot. No timing is recorded here.

## Resume steps (parked until the owner says go)

1. Merge the sshd hardening branch from the helper session (`reachy-helper-v3`) and deploy it.
2. In Home, forget the stale Reachy entry created by the failed pairing.
3. Add a robot in gateway mode. Do not declare `no_vendor_login`: the robot still accepts password login over SSH, so Home's password gate stays on. After pairing, rotate the robot password from the robot's Access tab in Home. Home shows the address, a control port from 62900 to 62999 and a one-time code, once.
4. Put the code in a mode 600 file, then on the robot run `home_pair.py --address <address> --control-port <port> --code -` with the file on stdin. The previous token and `agent.env` are kept as `.bak`.
5. If Home refuses the redeem, fix the reason and run `home_pair.py --promote`.
6. Restart the Agent, confirm `hub-endpoints.json` appears, then speak "Hey Reachy" and time wake to first audio from the Agent log and Home's turn trace.

Undo: copy `reachy-duplex-token.bak` and `agent.env.bak` back, then restart the Agent.

## Where to read more

- [Hotspot proof](hotspot-proof-2026-12-25.md)
- [Tailnet design](reachy-tailnet-2026-12-21.md)
