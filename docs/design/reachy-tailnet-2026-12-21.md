# Reachy on the tailnet: home, hotspot and a locked guest mode

Status: design note, 2026-12-21, updated 2026-12-24. Tailscale is installed and joined on the robot; the leased-port scheme below is built. The locked guest mode (Part 2) is still design only. Placement: design, never published.

## Bottom line

Both goals work, and Reachy is easier than StackChan. StackChan's ESP32 cannot run Tailscale, so it needed a third-party client squeezed into RAM. Reachy is a Raspberry Pi CM4 on Debian 13, so it runs the real `tailscaled` as a normal service. One tagged tailnet identity means home Wi-Fi, the phone hotspot and any other network all reach the hub the same way. The locked guest mode is a firewall plus per-network trust, and the robot already ships most of the firewall.

## What StackChan did (reused as ideas, not code)

From `stackchan` `docs/dev/stackchan-anywhere-network-2026-11-14.md`:

- The robot is its own tailnet node. A phone hotspot gives internet only and an iPhone does not share its own Tailscale with tethered devices, so a relay or travel router was rejected.
- Auth key is paste-only by an admin, tagged `tag:robot`, never in an image or commit, shown with its expiry. Home never calls the Tailscale API.
- The tailnet policy lets `tag:robot` reach only the hub's robot port.
- LAN first on the network marked home (name plus gateway hardware address), tailnet everywhere else, same protocol, two addresses (`link/address_walk.py`). The robot never offers its pairing token to an unknown LAN.
- Known bug to design around: handshakes started by the robot failed across far-apart relay regions unless the host pinged first.

## What Reachy already has

- `scripts/robot-conf/maipai.nft`: input drops everything except the hub, output drops everything except the hub, router DNS and DHCP, mDNS. `configure.sh` adds `oifname "tailscale0" accept` when `MAIPAI_TAILNET_ENABLED=1`.
- NetworkManager with saved networks and priorities. Measured 2026-12-09: the iPhone hotspot joins, gets an address, loads pages at about 110 ms. `link_watchdog.py` reconnects and falls back to a named profile.
- The daemon listens on 127.0.0.1 only.

## Part 1: home Wi-Fi and hotspot both reach Home

1. Install `tailscaled` from the Tailscale arm64 Debian repo through `agent/install.sh` (verify trixie packages exist, about 30 MB of RAM). Join with a paste-only key: `tag:robot`, reusable off, expiry set by the admin; `tailscale up --ssh=false --accept-dns=false --accept-routes=false`.
2. The robot talks to the hub by its tailnet name only. At home Tailscale finds the direct LAN path by itself, so there is no "which network am I on" logic and no second address. This is simpler than StackChan's walk; keep the walk only if a measurement shows home latency suffers.
3. Firewall gap to fix: the current output chain does not let `tailscaled` itself reach the internet, so a join would fail. Allow `meta skuid tailscale` out on UDP 41641, UDP 3478 and TCP 443, plus DNS and DHCP to the gateway. Everything else stays tailnet only.
4. Fix the hotspot-to-DERP risk by turning on the hub's `tailscale ping` keepalive from the robot side on connect (the StackChan lesson).
5. Add the hub's tailnet address to the admin address list so the hub can reach the robot over `tailscale0` (SSH and the daemon API). Done 2026-12-24.

Result: switch on the hotspot anywhere, the robot joins it by priority, joins the tailnet, and Home sees it.

## Part 2: locked guest mode (someone else's Wi-Fi)

Trust is per saved network. Home and the owner's hotspot are `trusted`. Any other profile is `guest` and the robot uses guest rules when a NetworkManager dispatcher script sees that connection come up.

Guest rules:

- Input: drop everything on `wlan0`. Only `tailscale0` accepts, and only from the hub. Nothing on the guest LAN can open a connection to the robot.
- Output on `wlan0`: DHCP, DNS to the gateway, and `tailscaled` as above. Nothing else leaves the robot except through `tailscale0`.
- Randomized MAC for guest profiles (`wifi.cloned-mac-address=random`), no mDNS, no LLMNR, no local discovery, no SSH on the LAN.
- Tailnet policy keeps `tag:robot` able to reach only the hub, so even a stolen robot cannot see the rest of the tailnet.
- If the tunnel is down, the robot is offline and local-only (faces, sounds, saved phrases), which matches the "complete without a hub" rule.

Limits to state plainly:

- A captive portal (hotel, airport) needs a browser login. The robot cannot do it, so use the hotspot there. Honest answer for the doc.
- The guest router and its owner still see that the robot exists, its MAC and the size and timing of Tailscale traffic. Content is encrypted. We cannot hide the existence of a WireGuard connection.
- Client isolation on the guest side is the router's job. Our input drop covers it for the robot, and the robot cannot be used to reach the guest LAN because output to it is blocked.
- A hostile guest network can only deny service, never read or alter anything, because all payload rides inside the tunnel.

## Robot baseline (measured 2026-12-21, before any Tailscale)

- Raspberry Pi CM4, aarch64, Debian 13 trixie, 4 cores, 3.8 GB RAM (2.9 GB available, 897 MB used, no swap in use), 3.0 GB free on a 14 GB card (78 percent full).
- **CPU is the scarce resource, not memory.** Load average was 6.7 on 4 cores (7.6 hours up). Two agent Python processes ran at about 125 to 145 percent each, plus about 15 percent and 8 percent for two more. The largest processes hold 300 MB, 235 MB and 172 MB.
- Wi-Fi: SKYNET (home, priority 100), phone-hotspot (priority 10), the robot's own Hotspot profile (does not autoconnect). wlan0 only; eth0 down.
- `/dev/net/tun` exists. The `wireguard` kernel module is not loaded. The Tailscale trixie repo answers (HTTP 200).
- `pollen` has passwordless root only for a short list (`nmcli`, `maipai-system`, daemon restarts). It has no passwordless `apt` or `nft`, so installing `tailscaled` needs a new narrow grant added to `maipai-system` by the owner, or a one-time owner-approved install.

What this changes: the budget is mostly CPU. A WireGuard data path at hotspot speeds is a few percent of one core, so the caps stand (`CPUWeight=20`, `Nice=10`), and the check that matters most is that agent frame time and audio do not slip while the tunnel carries a stream. Memory (under 64 MB capped) is about 2 percent of RAM and is not the risk. Disk: the 30 MB binary is fine at 3.0 GB free.

## Installed, not joined (measured 2026-12-22)

Helper version 2 is on the robot, the broad root grant is removed again, and `tailscaled` 1.106.6 is installed through `maipai-system tailscale-install`. It is logged out and has not joined any tailnet.

- Idle, logged out: 37 MB resident, 0.0 percent CPU after startup (4.7 percent for the first seconds), no restarts. `CPUWeight` 20 applied; `MemoryMax` 64 MB and `MemoryHigh` 48 MB are in the drop-in but the robot kernel disables the memory controller, so only `GOMEMLIMIT` limits memory.
- Disk: `tailscaled` 40 MB plus `tailscale` 31 MB (about 71 MB, not 30 MB as first estimated, because the Debian package ships two binaries). Free space went from 3.0 GB to 2.9 GB. The package also pulled in `iptables`, which `tailscaled` uses for its router rules ("iptables mode" in the log); check it does not fight our nft tables once joined.
- `Nice=10` was in the drop-in but the process showed nice 0: the daemon had been started before the drop-in existed and `enable --now` does not restart it. Fixed in helper version 3 (restart after install); the process now shows nice 10. The memory caps do nothing here (`cgroup_disable=memory`); see `docs/dev/agent/design-lessons.md`, which holds the measured numbers.
- Still to measure once a key joins: resident memory and CPU with a live tunnel and a stream, agent control-loop rate (38.6 Hz baseline) and audio dropouts while it runs.

## Joined (2026-12-22)

The robot joined as `reachy-mini` (tag `tag:robot`), reaches the hub's machine directly over the home network in 6 ms, and runs `tailscaled` at 43 MB and 0.1 percent CPU. Control loop 42 Hz with the tunnel up (baseline 38.6 to 39.9 Hz, noise dominates, no slowdown seen). The one-time key file was deleted from the robot after the join.

## Leased ports, the scheme that replaced the open ports (2026-12-24)

The first plan opened SSH, 3000 and 8787 between the two nodes. The built scheme opens one narrow range instead:

- **One range:** TCP 62900 to 62999 on the hub, nothing else. The intended tailnet policy lets `tag:robot` reach only that range on the hub, and lets the hub reach the robot's admin ports (22, 8000, 7860); the owner owns the policy file.
- **Roles, one leased port each:** `voice`, `avatar`, `vision`, `control`. The `control` role is the configured hub address (a port inside the range); the robot asks `/api/devices/me/hub-endpoints` for the other roles' ports, caches them, and asks again when a call fails. It never picks a port itself. `agent/home_ports.py` routes each Home call through the role for its path (microphone and speaker use `voice`, camera uses `vision`, everything else `control`), from the table in `agent/data/robot-network.json`. A configured address outside 62900 to 62999 is used as is, so a robot without leases still works.
- **Gateway:** the hub side of the lease (port handout, role to port mapping, the check that a caller holds the lease) lives in commons `bot-host`, so StackChan uses the same gateway. This repo holds only the robot's client half.
- **Admin direction:** the hub reaches the robot over `tailscale0` because its tailnet address (`100.x`, from `tailscale ip -4` on the hub) is in `MAIPAI_REACHY_ADMIN_ADDRESSES`; `20-ports.sh` puts that list in the `admin4` and `api4` sets of `maipai-input.nft`. Applied on the robot 2026-12-24 and proved from the hub's own tailnet address: TCP 8000 answered with HTTP 200 and SSH logged in. The address is set in the environment of the computer that runs `agent-deploy.sh`, never in the repo.

Lesson: `maipai-system tailscale-down` is a logout, which spends a single-use key. Helper version 3 adds `tailscale-stop` (plain `tailscale down`) and `tailscale-start` (plain `tailscale up`, same fixed flags, no key), both keep the login and node key; version 3 also restarts `tailscaled` after the install so the drop-in applies at once.

## Keeping it slim (owner ask 2026-12-21)

Choice: stock `tailscaled` in kernel TUN mode, capped by systemd, measured before and after. It is the only option that gives a tailnet node, direct LAN paths, hotspot traversal and relay fallback with no router changes. Plain kernel WireGuard is lighter (no daemon) but needs a port forward at the hub's router and breaks "turn on the hotspot anywhere", which StackChan already rejected.

Planned limits, all in the install script:

- systemd drop-in: `MemoryMax=64M`, `MemoryHigh=48M`, `CPUWeight=20`, `Nice=10`, `Environment=GOMEMLIMIT=40MiB GOGC=50`. The robot's agent and motors always win a contention.
- Run with `--no-logs-no-support`, no Tailscale SSH, no web client, no route or DNS acceptance, no exit node. Fewer features, fewer goroutines and no log upload.
- Keep `tailscale` and `tailscaled` as one multicall binary (about 30 MB on disk). If disk matters, a custom build with the upstream feature-omit build tags drops optional parts; try it only if the stock number is too big.
- Budget to prove on the robot: idle resident memory under 40 MB, idle CPU under 1 percent of one core, a join to reachable under 10 s, and no change in wake time, audio dropouts or motor jitter with the tunnel busy. Measure with `systemctl show tailscaled -p MemoryCurrent` and `pidstat`, before and after, and write the numbers here.
- Off-switch: trusted home network with direct path still runs the daemon (it is idle there). A `tailscale down` during motion is not needed unless the numbers say so.

These figures are expectations from how Go daemons of this kind behave, not measurements on this robot.

## Commons first (owner rule 2026-12-20)

This is bot-neutral. The record and settings panel go in commons `bot-host` behind a new capability (proposed name `private_network`, with a per-network trust field and the paste-only key flow), tagged and pinned here. StackChan declares it and its firmware fills it later. Reachy supplies the body parts: install of `tailscaled`, the nft templates, the dispatcher script. Hub side: Home shows tailnet status and the key expiry.

## Order of work

1. Probe the robot: `uname -m`, `apt-cache policy tailscale`, free RAM, `nft list ruleset`, saved profiles.
2. Commons: capability name and the shared settings panel; tag.
3. Reachy: install in `agent/install.sh`, firewall templates, dispatcher, drift check, `docs/user/agent/` page, `docs/dev/agent/design-lessons.md` entry.
4. Prove on the robot: home, hotspot, and a guest network with a port scan from a laptop on that network (nothing open) and a capture showing only Tailscale traffic.
5. Only the owner adds a key. Test keys live outside the repo.

## Not verified

Everything about the robot's current state, the Tailscale trixie arm64 package, and the DERP behavior on a hotspot. Facts above come from the repo and the StackChan notes.
