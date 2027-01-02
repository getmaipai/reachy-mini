---
title: Prior art 07, security and reverse engineering of the Reachy Mini daemon
type: reference
audience: developer
---

Daemon 1.16.0 on our robot has no authentication and listens on every interface. Pollen patched all six advisories, but any device on the Wi-Fi can still install apps, change Wi-Fi and drive the motors, and our own temporary sudo grant must be removed after the Wi-Fi work. A hub-only firewall and a token fix close most of it.

## Projects reviewed

| Name | Link | Verdict | One line |
|---|---|---|---|
| JFrog, bREACHYing the Perimeter | [post](https://jfrog.com/blog/reachy-http-request-hijacks-ai-robot/) | ADOPT (threat model) | Five CVEs and a chain from one HTTP request to root; most now patched, root cause (no auth, wide bind, sudo) is not |
| Six GitHub advisories of pollen-robotics/reachy_mini | [list](https://github.com/pollen-robotics/reachy_mini/security/advisories) | ADOPT (checklist) | Each one is checked below against the code on our robot |
| nlm/reachy-mini-sdk-go | [repo](https://github.com/nlm/reachy-mini-sdk-go) | ADAPT (protocol notes) | MIT Go client, about 60 daemon routes, signalling on 8443; no auth code because there is none to call |
| Seeed wiki, Home Assistant integration | [page](https://wiki.seeedstudio.com/reachymini_development_cases_home_assistant/) | WATCH | Confirms "No auth, LAN-only trust" and the five polled routes |
| Pollen blog, One Protocol to Move Them All; mobile app BLE and OAuth code | [blog](https://pollen-robotics.com/reachy-mini/blog/webrtc/), [app](https://github.com/pollen-robotics/reachy_mini_mobile_app) | ADAPT (BLE and device-code flows) | Sealed Wi-Fi password over BLE, RFC 8628 sign-in; both need the Pollen cloud for the full path |
| Live audit of our robot (read only) | this file | n/a | Measured exposure, versions, sudoers, firewall state |

Sections 6 and 7 rows not read in depth: reachy_mini_signalling, reachy_mini_central_signalling, reachy_mini_daemon_rs (not needed for exposure; the central one is covered through its advisory).

## Live audit of our robot (read only)

Method: ssh as `pollen` with the stadium key, read-only commands, plus HTTP GET and one OPTIONS request from the Mac. Nothing was changed, started or stopped. Every line is measured on 2026-12-09 to 2026-12-10.

| Check | Result |
|---|---|
| OS, kernel | Debian 13 (trixie), 6.18.33+rpt-rpi-v8, aarch64 |
| Daemon | `reachy_mini` 1.16.0 (released 2026-12-04, the latest tag), fastapi 0.166.0, uvicorn 0.56.0, starlette 1.10.0 |
| TCP listeners | `0.0.0.0:8000` (daemon, user pollen) and `0.0.0.0:22` plus `[::]:22`. Nothing on 8443 or 7447 |
| UDP | 5353 mDNS on every interface (daemon and avahi) |
| Bind code | `daemon/app/main.py:123-133`: `--fastapi-host` wins, else `0.0.0.0` when `--wireless-version`; the daemon runs with `--wireless-version` |
| Authentication on port 8000 | None. `GET /api/daemon/status` answered 200 from the Mac with no credential; the OpenAPI list has 106 paths and no auth dependency in any router that changes state |
| CORS | `daemon/app/main.py:79`: regex allows only localhost, 127.0.0.1, tauri and capacitor origins. An OPTIONS preflight with `Origin: http://evil.example` returned 400 "Disallowed CORS origin" |
| Firewall | `nft list ruleset` printed nothing and iptables is absent, so no firewall. Our `scripts/robot-conf/maipai.nft` is not applied on this unit |
| sudoers | Stock: `/etc/sudoers.d/010-pollen-reachy` grants `pollen` passwordless sudo only for a Cmnd_Alias of 11 commands (including `/usr/bin/nmcli` and `chown -R /venvs`); everything else needs a password (our earlier check on this robot before the grant: `sudo: a password is required`). Our grant: `/etc/sudoers.d/pollen-nopasswd` with `pollen ALL=(ALL) NOPASSWD:ALL`, added by the owner on 2026-12-09 at about 20:3x GMT (file dated 20:26) so our session could change Wi-Fi profiles. It is temporary and not part of the stock image |
| ssh | Key login works; sshd_config has no PasswordAuthentication line, so the Debian default (password login allowed) applies. Unknown whether the account has a password |
| Bluetooth | `bluetoothctl show`: Powered yes, Discoverable yes, DiscoverableTimeout 0 (forever), Pairable yes. Service `reachy-mini-bluetooth` runs as pollen and calls `sudo` on scripts in `/bluetooth/commands` (root-owned, 4 scripts) |
| Hugging Face sign-in | `GET /api/hf-auth/status` answered with `is_logged_in: true` and the account name, unauthenticated. The token file `~/.cache/huggingface/token` has mode 644 (world readable). I did not read it |
| Central relay | `GET /api/hf-auth/relay-status`: state stopped, "Relay not initialized". No established outbound connection existed at audit time |
| Side effect of the audit | The GET to `central-robot-status` made the daemon call `https://huggingface.co/api/whoami-v2` (daemon journal, 04:51). A harmless read still reached the cloud; see L-07-12 |

## JFrog, bREACHYing the Perimeter

What it is: a security write-up by JFrog Security Research, published 2026-11-03, covering five CVEs in the Reachy Mini daemon and Bluetooth service. Source: fetched page, `read-in-docs`.

CVEs as the post lists them (no CVSS and no per-CVE affected range in the post):

| CVE | Issue | Dates | Matching GHSA |
|---|---|---|---|
| CVE-2026-53605 | Local privilege escalation, patched in "0.2.7" on 2026-05-27 | reported 2026-05-17 | None in the public list; "0.2.7" does not fit the 1.x numbering, so unconfirmed |
| CVE-2026-55419 | Unrestricted upload at `/api/media/sounds/upload` | published 2026-06-15 | GHSA-m2pc-3q4q-w6jr (same CVE, same date) |
| CVE-2026-62661 | Bluetooth `CMD_` path traversal | published 2026-08-11 | GHSA-vg3x-4hxm-3gxm (GitHub says 2026-08-10) |
| CVE-2026-96455 | Unauthenticated app install, code runs as `pollen` | published 2026-09-23 | None in the public list |
| CVE-2026-96456 | Bluetooth PIN race (global `connected` flag) | published 2026-09-23 | GHSA-993g-hgjh-whmf (GitHub says 2026-09-30, no CVE id) |

The exploit chain, step by step as JFrog describes it:

1. The daemon binds `0.0.0.0:8000` in every mode; `--localhost-only` never reached the uvicorn bind. It announces itself over mDNS as `reachy-mini.local`.
2. One POST to `/api/apps/install` with `source_kind` "local" and an attacker tarball path makes `uv pip install` run the package's `setup.py` as `pollen`.
3. `pollen` has passwordless sudo, so the code writes a systemd unit and an SSH key for root, which survive reboots. On the stock image `pollen` has passwordless sudo only for the 11-command list above, so this step needs a further hop (for example through `nmcli` or `chown -R /venvs`) or an older image. Whether JFrog tested an image with full `NOPASSWD:ALL` is unknown; the post does not say.
4. Browser variant: `allow_origins=["*"]` let any web page call the daemon. The page checks `/api/hf-auth/status`, then calls `/api/apps/install-private-space`, which installs an attacker Space using the owner's stored token, and polls `/api/apps/job-status/<uuid>`. The demo ends in a reverse shell.
5. Bluetooth route to root: upload a script over HTTP (55419), take over the PIN session (96456, "Just Works" pairing plus a global flag; the 5-character PIN had no brute-force limit), then run it with a `CMD_` path that escapes `commands/` (62661); the script runs under sudo.
6. Impact: motors, camera and microphone; `/api/wifi/forget_all` and `/api/wifi/setup_hotspot` move the robot to an attacker network; mDNS makes worm-style spread possible.

Vendor response: reports on 2026-05-17 and 2026-06-09, patches during the summer. JFrog says v1.11.0 "is not vulnerable to these issues" but does not map each CVE to a fix version, and does not say whether all five are fixed (`read-in-docs`).

What is still unfixed on 1.16.0, checked in the code on our robot:

- The daemon still has no authentication and still binds `0.0.0.0` on the wireless build (`daemon/app/main.py:131-133`). The post's own complete fix (auth on state-changing routes) is not done.
- `/api/apps/install` now refuses non-Space sources (`daemon/app/routers/apps.py:73-80`, `source_kind != HF_SPACE` returns 400), which closes the "local tarball" form. Whether an arbitrary Space URL is accepted by the install job is `unknown`; I did not send the request. Treat as open until proven.
- `/api/apps/install-private-space`, `/update/start-from-ref`, `/wifi/forget_all`, `/wifi/setup_hotspot`, `/api/hf-auth/save-token` and `/api/move/ws/raw/write` have no auth dependency (route list from `/openapi.json`; `update.py:117`, `move.py:278`).
- Stock `pollen` has a narrow passwordless sudo list; this robot additionally carries our own `NOPASSWD:ALL` grant (see audit).

Take: ADOPT as the threat model. Avoid: relying on "version >= 1.11.0 is safe", which the post itself does not prove.

## The six GitHub advisories

Read through the GitHub API on 2026-12-09 (`gh api repos/pollen-robotics/reachy_mini/security-advisories`). "On our robot" is read from the installed 1.16.0 code or live behavior.

| Advisory | CVE, CVSS | Affected, fixed | Status on our robot (1.16.0) |
|---|---|---|---|
| GHSA-q5c4-34xp-mvw9, `/ws/sdk` audio upload writes to any path | none, 6.5 (AV:N, PR:N) | 1.8.0 to 1.12.0, fixed 1.12.0 | Fixed. `daemon/commands.py:760` rejects ids that fail `_SAFE_UPLOAD_ID_RE` (`read-in-code`). The advisory body still says "not fixed in any released version", written at 1.10.0 |
| GHSA-m9v6-6rpp-w3vc, central signalling caches a revoked HF token forever | none, 8.8 | hosted service, no versions; fixed on `main` by commits b016c2d49e and f1da7a16fe | Not our code. Matters only if the robot signs in to Pollen central. Relay is stopped on our unit |
| GHSA-gc5w-x8p5-cx27, XSS in the HF OAuth callback reaches `/update/start-from-ref` and `/api/move/ws/raw/write` | none, 8.8 (UI:R) | 1.3.0 to 1.9.0, fixed 1.12.0 | `hf_auth.py:5` imports `html.escape` (`read-in-code`); not exercised. Advisory range field says "< 1.12.0", the body says "<= 1.9.0" |
| GHSA-vg3x-4hxm-3gxm, Bluetooth `CMD_` path traversal | CVE-2026-62661, 7.2 (PR:H) | "latest", no patched version listed | Fixed in code: `bluetooth_service.py:1100-1104` takes the last path part and requires `[A-Za-z0-9_-]+`. GitHub still lists no fix |
| GHSA-m2pc-3q4q-w6jr, sound upload accepts any file type | CVE-2026-55419, 5.3 | "latest", no patched version listed | Fixed in code: allow-list of 8 audio suffixes (`routers/media.py:33`, `:248`) and a size cap middleware (`main.py:432-438`). Not exercised |
| GHSA-993g-hgjh-whmf, BLE PIN session shared with a second device | none listed (JFrog: CVE-2026-96456), 6.3 (AV:A) | < 1.12.0, fixed 1.12.0 | Mostly fixed: session bound to the BlueZ device path (`:390`, `:1097`), 300 s session, throttle after 3 misses (5 s doubling to 300 s, `:754-756`). Advisory's own "Residual Risk" says an attacker who spoofs the address after the owner disconnects still inherits the session |

Comparison with JFrog: three match (55419, 62661, 96456). Three advisories are not in JFrog's list: q5c4 and gc5w and m9v6, credited to other researchers (manus-pi and puffert). JFrog's 96455 and 53605 have no public GHSA, and our code also cites a seventh id, GHSA-p4cp-8gwf-3fgv, in the CORS comment (`main.py:78`) that is not in the public list. The GitHub list shows 6, so there are unpublished advisories.

Other findings from the audit that no advisory covers: world-readable HF token file, public hardware id plus PIN derived from the USB audio serial (below), and the open Bluetooth radio.

## nlm/reachy-mini-sdk-go

What it is: a from-scratch Go client for the daemon, MIT, 7,202 lines of Go of which 4,006 are tests, one commit visible in a shallow clone, no issues or pull requests (`gh issue list`, `gh pr list` both empty). Built from the daemon's live `/openapi.json` plus the GStreamer webrtcsink protocol.

How it works (`read-in-code`):

- Client is `reachymini.New("http://host:8000")`; no credential argument exists. This matches the daemon: nothing to authenticate to.
- About 60 routes are wrapped: `/api/state/*` (full, doa, imu, head pose, `ws/full`), `/api/move/*` (goto, set_target, `ws/set_target`, wake_up, goto_sleep, stop, recorded datasets), `/api/motors/set_mode/`, `/api/media/*` (play_sound, sounds, upload, tracking, wobbling), `/api/volume/*`, `/api/daemon/*`, `/api/apps/*`, `/api/kinematics/*`, `/api/camera/specs`. Not wrapped: `/ws/sdk`, `/update/*`, `/wifi/*`, `/api/hf-auth/*`, `/logs`, `/api/move/ws/raw/write`, Bluetooth. Our robot exposes 106 paths, so about 40 are unwrapped, and those are the sensitive ones.
- Media: WebRTC signalling on 8443 using the `webrtcsink` message set (`type` values `setPeerStatus`, `list`, `startSession` with `peerId`, `sessionStarted`, `peer` carrying SDP; `webrtc_signalling.go:21-40`, `:211`). H.264 hardware video on the Wireless, VP8 on the simulator, Opus audio decoded and encoded through `ffmpeg`.
- Our robot has nothing on 8443 now (media released, `ss` shows only 8000 and 22), so signalling starts on demand: unknown trigger.

Findings it records (`read-in-docs`, README "Known issues"):

- `gravity_compensation` returned HTTP 500 on daemon 1.8.1; motor mode does not survive a restart; motion routes return 200 and an id when motors are disabled (same as pollen issue [#1306](https://github.com/pollen-robotics/reachy_mini/issues/1306)).
- A restart leaves the motors compliant and the head can fall.
- Every WebRTC stream is its own consumer and its own encoder; use one `OpenAudioSession` for mic and speaker. Camera first frame about 2 s on a Wireless with daemon 1.11.0 (claimed, author-run); about 2 of 60 back-to-back captures gave no frame in 15 s.
- Install, remove and update app calls were never run live (the author avoided state change).

License: MIT, so ideas and the route list may be reused; copy no code without keeping the notice. Take: ADAPT the route and message-shape list into a contract test (below). Avoid: the ffmpeg subprocess pattern on a CM4 (CPU cost unknown, not measured by the author).

## Seeed and other reverse-engineering write-ups

- Seeed Home Assistant page (`read-in-docs`): "No auth, LAN-only trust"; polls `GET /api/daemon/status`, `/api/daemon/robot-app-lock-status`, `/api/state/doa`, `/api/volume/current`, `/api/volume/microphone/current` every 30 s; mDNS service `_reachy-mini._tcp.local.` with TXT `model=ReachyMini` and `ws_path=/ws/sdk`; warns "Do not expose port 8000 directly to the internet". That is the contract our firewall must keep open for the hub.
- The other Seeed pages (reflash, branch install) were not read; the index marks them "not read".
- No independent firmware or radio reverse engineering was found; the index search of Discord and forums found nothing reachable.

## Pollen WebRTC blog, BLE first boot and Hugging Face sign-in

Blog (`read-in-docs`): the mobile app discovers the robot, joins it to Wi-Fi and pushes recovery updates over BLE; WebRTC takes over once online. Discovery is gated by the user's HF token ("no long-lived robot password"). The central is a Hugging Face Space that registers robots, lists them for an account and relays offer, answer and ICE; media then goes peer to peer. The blog does not describe a local-only mode, PIN scheme or token storage.

The app and robot code fill the gaps (`read-in-code`):

- BLE service `12345678-1234-5678-1234-56789abcdef0`, command characteristic `...def1` (write), response `...def2` (read, notify), status `...def4/5/6/7` (network, system, available commands, hardware id). The advert carries the same name for every robot (`FIRST_TIME_SETUP_PLAN.md` 4.1).
- Commands: `PING`, `PIN_<pin>` (300 s session), `WIFI_KEYEX`, `WIFI_STATUS`, `WIFI_SCAN`, `WIFI_CONNECT_ENC`, `WIFI_FORGET`, `SET_NAME`, `UPDATE_CHECK/START/INFO`, `CMD_<script>`. `bluetooth_service.py:1050-1092`.
- Sealed Wi-Fi password: X25519 key exchange, HKDF-SHA256 salted with the PIN, AES-256-GCM with the SSID as associated data. Pairing itself is "Just Works" with no protection against a man in the middle; the PIN-keyed key is what authenticates.
- PIN = last 5 characters of the USB audio device serial (`get_pin`, `bluetooth_service.py:1372-1390`). On our robot that serial is 18 decimal digits (shape only; value not read). The public `hardware_id` is `sha256(serial)[:16]` and is returned unauthenticated by `/api/daemon/status` and over GATT. Whether serials are sequential enough to invert the hash is `unknown`; do not test by brute force.
- Account link: device-code OAuth (RFC 8628) at `/api/hf-auth/oauth/device/start` and `/status/{id}` (daemon 1.10 and later; the app falls back to `/api/hf-auth/oauth/begin`). The robot polls Hugging Face itself, so nothing needs to reach it. `useSetupMachine.ts:98-124`.

Take for MaiPai: ADAPT the BLE provisioning design (sealed password, throttle, device-bound session) for our own first boot; REJECT the sign-in and central relay for Local, because both send identity to Hugging Face. WATCH the PIN derivation: a 5 digit PIN with a 5 s to 300 s throttle is acceptable at BLE range only if the radio is off after setup.

## MaiPai hardening list

Each row: advisory or finding, effect on a home install, the fix we can ship, and a proof. Fix locations: `scripts/robot-conf/configure.sh` (root, runs through `install-reachy.sh`), `scripts/robot-conf/maipai.nft`, and a new hardening step for `spark/install.sh`. Proofs are run from the Mac or the hub; none sends a state-changing request.

| ID | Item | Effect on a home install | Fix in our installer and rules | Proof test (threshold) |
|---|---|---|---|---|
| H1 | No auth and `0.0.0.0:8000` (JFrog step 1, 96455) | Any phone or laptop on the Wi-Fi, a guest, or a smart-TV app can move, record, install, update, re-network | Apply `maipai.nft` on every unit, MaiPai Agent included: input policy drop, port 8000 only from the hub address, `lo` accepted so the kit service still works. MaiPai Agent has no hub, so use the Mac or phone address list instead | From a non-listed host `curl -m3 http://reachy-mini.local:8000/api/daemon/status` exits 28 (timeout); from the hub address it returns 200. Run before and after reboot |
| H2 | Our temporary `pollen` `NOPASSWD:ALL` grant, and the stock 11-command list (JFrog step 3, LPE 53605) | With the grant, any code run as pollen (app, setup.py, bug) is root and persistent; the stock list is narrower | Remove `/etc/sudoers.d/pollen-nopasswd` when the Wi-Fi work is done (after `visudo -cf` of what remains); keep `maipai-motor-recover` (restart daemon only) | As pollen `sudo -n true` fails with `a password is required` (exit 1); `sudo -n /usr/bin/systemctl restart reachy-mini-daemon.service` still works. Re-run `sudo -l` and compare to the stock list |
| H3 | `/api/apps/install` arbitrary Space, `install-private-space` with stored token (96455, JFrog step 4) | Code from an attacker Space runs as pollen; the owner token is reachable | H1 closes the network path. Also do not sign in to Hugging Face on a MaiPai robot (`DELETE /api/hf-auth/token` is a state change: do it in the installer, once) | `GET /api/hf-auth/status` returns `is_logged_in: false`; the token file does not exist |
| H4 | HF token file mode 644 and account name public (audit) | Any local process or app reads the token; any LAN device learns the account | `chmod 600` now; delete as in H3 | `stat -c %a ~/.cache/huggingface/token` prints 600 or the file is absent |
| H5 | Daemon calls huggingface.co on harmless GETs (audit) | Breaks "nothing leaves the home"; reveals the robot is on | Output rules in `maipai.nft` already allow only the hub, DNS and DHCP; keep `telemetry_enabled=false` (plan line 36). Set the HF cache to offline (`HF_HUB_OFFLINE=1` in the kit environment) | `journalctl -u reachy-mini-daemon` shows zero `huggingface.co` lines over 10 minutes of normal use; nft output drop counter rises only for blocked tries |
| H6 | CORS wildcard (JFrog step 4; GHSA-p4cp-8gwf-3fgv) | A web page the owner opens could drive the robot | Fixed in 1.16.0 (regex allow-list). Pin the daemon to 1.16.0 or later | OPTIONS with a foreign `Origin` returns 400 (measured on our robot) |
| H7 | XSS in the OAuth callback (GHSA-gc5w) | Same-origin script reaches update and raw motor routes | Fixed 1.12.0 and later; with H3 the callback is never used | `reachy_mini.__version__ >= 1.12.0` and `grep -c "html import escape" hf_auth.py` is 1 |
| H8 | `/ws/sdk` upload traversal (GHSA-q5c4) | Overwrite files as pollen from the LAN | Fixed 1.12.0; H1 limits who can try | `grep -c _SAFE_UPLOAD_ID_RE daemon/commands.py` is 2 or more; no write test |
| H9 | Sound upload (GHSA-m2pc, 55419) | Plant a file for a later chain | Fixed (allow-list, size cap) | `grep -c ALLOWED_SOUND_EXTENSIONS routers/media.py` is 2 or more |
| H10 | BLE traversal and PIN race (GHSA-vg3x, 993g) | A person within about 10 m reaches root scripts (4 files) or Wi-Fi reset | Code fixed; residual risk remains. Disable the radio after setup: `systemctl disable --now reachy-mini-bluetooth`, `rfkill block bluetooth`, and make the installer survive the boot-time service rewrite (experience row B02) | After reboot `bluetoothctl show` says `Discoverable: no` or the controller is absent; test that B02 does not re-enable it |
| H11 | Central signalling session expiry (GHSA-m9v6) | Only affects robots signed in to Pollen central | Never sign in (H3); block egress (H5) | `GET /api/hf-auth/relay-status` shows `state: stopped` after a reboot |
| H12 | Wi-Fi routes `forget_all`, `setup_hotspot` (JFrog step 6) | A LAN device can strand the robot on a new network | H1; our `/wifi` handling stays on the hub path only | From a non-listed host a TCP connect to 8000 fails; no POST needed |
| H13 | Factory sudo list includes `nmcli` and `chown -R /venvs` (audit) | Wider than needed if pollen is compromised | `unknown` whether `nmcli` as root reaches a shell; remove entries MaiPai does not use | `sudo -n -l` lists only the entries on our allow list |
| H14 | ssh password login and the always-on sshd | A guessed password gives a shell | Set `PasswordAuthentication no` in a drop-in; the nft rule already limits ssh to the hub | `ssh -o PreferredAuthentications=password -o PubkeyAuthentication=no` is refused |

Do not run H1 over a live ssh session without keeping the hub address in the rule; `configure.sh` already requires hub, router and subnet arguments.

## Cross-cutting lessons

1. The stock design trusts the LAN. Every later fix (CORS, upload checks, BLE regex) hardens one door; none adds an owner check. For a home product that holds a camera and a microphone, the network rule is the main control, so MaiPai's firewall is not optional.
2. Public advisories lag the code. Fixes shipped in 1.12.0 to 1.16.0 while GitHub still lists "latest" with no patched version for two of the six. Read the installed code, not the advisory fields.
3. Sudo plus anything that runs code is root. Our own `configure.sh` already uses a one-command rule; a temporary `NOPASSWD:ALL` grant undoes it and must be removed when the work ends.
4. A stock readout leaks identity: account name, hardware id and the cloud call on a harmless GET. Local-only claims need an egress rule and a journal check, not a setting.
5. A PIN derived from a hardware serial, with the hash of the same serial public, is a design to measure, not assume.

## Lessons catalog

| id | kind | what happened | numbers | symptom | root cause | workaround or fix and where | CM4 / Local | plan entry |
|---|---|---|---|---|---|---|---|---|
| L-07-01 | RISK | Daemon is unauthenticated and binds all interfaces on the wireless build | port 8000, 106 paths (measured) | Any LAN device can move the robot or read status | Design trusts LAN; `main.py:131-133` | nft input rule limited to the hub: `scripts/robot-conf/maipai.nft` | Yes / Yes | P18, new P27 |
| L-07-02 | RISK | Our own temporary `NOPASSWD:ALL` grant for `pollen` is on this robot; stock needs a password outside 11 commands | file dated 2026-12-09 20:26, added by the owner for Wi-Fi changes (measured; stock check: `a password is required`) | None until abused | Deliberate grant, easy to forget | Remove `/etc/sudoers.d/pollen-nopasswd` when the work is done; `configure.sh` keeps `maipai-motor-recover` | Yes / Yes | P27 |
| L-07-03 | FIX | CORS wildcard replaced by a local-only regex | OPTIONS foreign origin returns 400 (measured) | A web page can no longer drive the robot | JFrog step 4; GHSA-p4cp-8gwf-3fgv | Daemon 1.16.0 `main.py:79`; keep the pin at 1.16.0 or later | Yes / Yes | P19 |
| L-07-04 | FIX | Sound upload now has a suffix allow-list and size cap | 8 suffixes (read-in-code) | Non-audio uploads rejected | CWE-434, GHSA-m2pc | `routers/media.py:33,248`, `main.py:432` | Yes / Yes | P27 |
| L-07-05 | FIX | BLE `CMD_` name limited to `[A-Za-z0-9_-]+` and bound to the authed device | session 300 s, throttle 5 s to 300 s after 3 misses (read-in-code) | Out-of-folder scripts refused | GHSA-vg3x, GHSA-993g | `bluetooth_service.py:1097-1104`, `:754-756` | Yes / Yes | P18 |
| L-07-06 | RISK | BLE radio is discoverable and pairable with no timeout; PIN is the last 5 digits of the audio serial | 18-digit serial, 5-digit PIN (measured shape) | A nearby person can try PINs after the throttle | Always-on advert; advisory residual risk (address spoof) | Disable the service after setup (H10); prove B02 does not undo it | Yes / Yes | P18, P27 |
| L-07-07 | RISK | Public hardware id is a hash of the same serial that sets the PIN | 16 hex chars (measured) | None visible | Both derive from one serial | Test serial entropy offline with our own unit only; otherwise treat as WATCH | Yes / Yes | P27 |
| L-07-08 | RISK | HF token file is world readable and the account name is public | mode 644 (measured) | Any local process or LAN device learns the account | Token cache default mode; unauthenticated `/api/hf-auth/status` | `chmod 600`; delete the token (H3, H4) | Yes / Yes | P27 |
| L-07-09 | BUG | GitHub advisory fields disagree with the code and with each other | q5c4 body says unfixed, range says fixed 1.12.0; gc5w range "< 1.12.0" vs body "<= 1.9.0"; two advisories list no fix | Confusing patch status | Advisories edited after the fix | Verify in installed code (H6 to H9), not in the field | n/a / Yes | P19 |
| L-07-10 | LESSON | JFrog's "v1.11.0 is not vulnerable" and GitHub's "1.12.0" disagree | 1.11.0 vs 1.12.0 | A fleet on 1.11.0 may keep two bugs | Vendor statement is per issue, not mapped | Pin at 1.16.0 or later and check by grep | Yes / Yes | P19 |
| L-07-11 | RISK | App install of an arbitrary HF Space may still run code as pollen | refusal only for non-Space kinds (`apps.py:73-80`) | Unknown app appears and runs | Space code is installed with pip as pollen | H1 plus H2; do not test install on a live unit | Yes / Yes | P27 |
| L-07-12 | BUG | A read-only GET makes the daemon call huggingface.co | `whoami-v2` at 04:51 (measured) | A "local" robot contacts the cloud when polled | `central-robot-status` revalidates the token | Egress drop rules; no HF login; check the journal | Yes / Yes | P20, P27 |
| L-07-13 | WORKAROUND | Go SDK treats motor mode as unreliable and always calls `EnsureMotorMode` first | restart resets to disabled (author, real hardware) | Moves return 200 and nothing moves | Daemon returns an id with torque off (issue #1306) | Check mode before each move; same as our P09 guard | Yes / Yes | P09 |
| L-07-14 | PERF | Each WebRTC consumer starts its own encoder; first camera frame about 2 s | 1280x720, Wireless, daemon 1.11.0 (author, claimed); 2 of 60 captures gave no frame in 15 s | Slow or missing first frame | Per-session encoder | One audio session for mic and speaker; retry frame grabs with a 15 s timeout | Yes / Yes | P14 |
| L-07-15 | FIX | BLE provisioning seals the Wi-Fi password with X25519, HKDF salted by the PIN and AES-GCM | key rotates about 10 min (read-in-docs) | No clear password on the air | Just Works pairing gives no MITM protection | Adapt for our own setup flow (`FIRST_TIME_SETUP_PLAN.md` section 3) | Yes / Yes | P18 |
| L-07-16 | LESSON | Dead end: the "local only" flag never changed the bind; settings that look like isolation did not isolate | `--localhost-only` ignored (JFrog, claimed) | Robot reachable although set local | Flag not wired to uvicorn | Do not trust flags; prove with a connect from a second host | Yes / Yes | P27 |
| L-07-17 | RISK | Launcher rewrites service files at every boot (row B02), so local edits to the Bluetooth unit may be undone | unknown | Radio comes back after reboot | Healing step in `launcher.sh` | Prove with a reboot test before relying on it | Yes / Yes | P27 |

## Changes to our plan

- P18 (network and fallback Wi-Fi): apply `maipai.nft` on MaiPai Agent and Local units; keep the hub, router and phone address list; add the BLE sealed-password flow. Proof: from a host not on the list, `curl -m3 http://reachy-mini.local:8000/api/daemon/status` times out (exit 28); from the hub it returns 200; both after a reboot.
- P19 (updates): require daemon 1.16.0 or later and a grep-based check of the six fixes (H6 to H9). Proof: `bash scripts/verify.sh robot-security-versions` prints 6 of 6 OK; any failure exits 1.
- P20 (errors and offline behavior): add a "no cloud on a read" check. Proof: 10 minutes of normal use leaves zero `huggingface.co` lines in the daemon journal.
- New P27 (hardening and exposure), small: remove the unscoped sudoers file, set the token mode or delete the token, disable the BLE service after setup, turn off ssh password login, write `scripts/verify-robot-exposure.sh` that runs H1 to H14 proofs read only. Proof: the script exits 0 with 14 of 14 lines OK on a fresh install and exits 1 when `pollen-nopasswd` is put back (test on a spare unit).
- P09 (movement): keep the motor-mode check before every move (L-07-13). Proof: with motors disabled a move request makes our host report an error within 1 s.
- Contract test from the Go SDK route list: our host refuses to start if a route it uses is missing from the robot's `/openapi.json`. Proof: the test lists the routes we use (about 20) and compares with the live 106; zero missing.
