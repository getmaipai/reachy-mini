---
title: "home_pair: one pairing definition in commons"
status: architect APPROVED with five changes (applied below); gateway relation added after; independent diff review running before the Reachy side lands
---

# home_pair: one pairing definition in commons

**Summary.** Pairing with Home (code, poll, redeem, enrollment code, leased address) is defined twice: commons `link/client.py`
(`HubLinkClient`, used by StackChan, needs `requests` and `pydantic`) and Reachy `agent/home_pair.py` (urllib, no extra packages,
because the robot has the standard library and `websockets` only). Platform rules 1 and 4 say one definition of the protocol; the token store is a second thing, recorded below. Credentials surface:
`docs/CREDENTIALS.md` applies.

## What each side does today

| Step | Commons `HubLinkClient` | Reachy `home_pair.py` |
|---|---|---|
| Request a code | `POST /api/auth/quick-connect/code`, label, kind robot, capabilities, optional `pairing_secret` from a 0600 file | same route and body; `pairing_secret` from `--code` or stdin |
| Poll | `GET .../poll?poll_token=`; approved, expired, 5 minute limit | same; 10 minute limit; plain-words errors |
| Redeem | `POST /api/auth/devices/redeem`, 401 or 403 means revoked, reads the cookie | same; returns the cookie line |
| Identity check | pinned TLS fingerprint (https) or mDNS instance id before every redeem | none; trust comes from the household CA (`AGENT_HOME_CA`) |
| Token store | `PairingStore` JSON (pydantic), 0600 | one text file `~/.config/maipai/reachy-duplex-token`, 0600, read by `home_client.py` |
| Transport | `requests.Session` | `urllib` plus the household CA context |

The protocol (routes, body fields, statuses, cookie parse, error words) is the same. What differs is transport, store and the
identity check.

## Relation to the gateway pairing that landed in commons (bot-host 0.89.0)

Read first: commits `8c9110ea7`, `5b348845c`, `8ddb5cd75` (tag `bot-host-v0.89.0`). They are the SERVER side: the robot gateway lets a
gateway-mode robot that has no device token yet reach `POST /api/auth/quick-connect/code` and `GET .../poll` (group `pairing`, open
only while its pairing window is open, exact paths, the only query is `poll_token` of 1 to 256 URL-safe characters, bodies under 4096
bytes, 20 requests a minute) and `POST /api/auth/devices/redeem` (group `enrollment`, the device token in the body is the credential).
It defines no client, so it is not a second definition of the same thing; it is the other end of this one.

- What Reachy's token-for-cookie redeem maps to: the gateway's `enrollment` route `POST /api/auth/devices/redeem`; the cookie comes back
  from Home through the gateway untouched (`Set-Cookie`), which `pairing_flow.cookie_line` reads.
- What the shared module lacked: nothing for the redeem. The client side now has a test (`test_the_flow_stays_inside_what_the_gateway_lets_a_not_yet_paired_robot_send`) that
  the flow's paths, its poll query and its body sizes stay inside the gateway's limits, so a change on either side fails a test.
- A robot paired through the gateway uses leased `http://<address>:<control port>` addresses; `pairing_flow.leased_url` is that check.

## Decision (done in commons `1dcb7ea7a`, bot-host 0.90.0; the Reachy seam lands only with the pin to that tag)

1. Commons gets one transport-free definition, `link/pairing_flow.py` (capability `hub_pairing`): the routes, the request body
   (`label`, `kind`, `capabilities`, optional `pairing_secret`, taken as a string: reading a secret file, with its 0600 and owner check, stays in `client.py`), `poll` until approved or expired with an injected clock and
   sleep, `redeem` returning the cookie line, `leased_url` (the Add a robot address and control port range check), and every
   error sentence. It takes one injected callable, `send(method, url, body, headers) -> (status, json, set_cookie)`, and a REQUIRED `verify_identity` hook with no default, so no caller can skip the check by leaving it out. `HubLinkClient` passes its fingerprint/mDNS check; Reachy passes an explicit no-op that names why (no pinning yet).
2. `HubLinkClient` keeps its public API and calls the flow with a `requests` sender, so StackChan behaves the same (its tests
   are the proof). Its identity check stays where it is and is called by the flow through a hook.
3. Reachy `home_pair.py` shrinks to the body seam: the urllib sender with the household CA, `agent.env` reading, the token file
   path and 0600 write, the CLI. No change to the token file, so a paired robot stays paired.
4. A robot-neutral urllib sender is also reusable by any small body, so it lives in commons (`link/plain_sender.py`), not here.

## Credentials rules checked (docs/CREDENTIALS.md)

- Token and enrollment code are never logged, never put on a command line (`--code -` reads stdin, kept), never returned by
  an API; error messages carry the route and status, never a body that could echo a secret.
- The token file stays 0600 and is written by `save_token`; the flow never writes files, so no second store appears.
- No new network destination; the CA context applies to calls to Home only, as now.
- Reachy gains no identity pinning in this change (behavior unchanged). Its leased `http://` path (the tailnet encrypts it) has no
  pinning at all, and commons has none for http beyond a weak mDNS check that it also skips for `hub-host-configured`. Pinning for
  the robot changes what it trusts, so it is a tracked backlog item (the Backlog section below), not "later".
- Two token stores remain: commons `PairingStore` (JSON) and Reachy's bare token file. Merging them would re-pair every robot, so
  this change keeps both and records the retire-or-merge item in the Backlog section. The protocol has one definition; the store does not yet.

## Proof required before landing

- Commons: flow tests (approve, expire, timeout, 401/403, missing cookie, leased address errors); one test that neither error text nor
  log records ever contain the poll token, the device token, the enrollment code or a response body (Reachy's `_error_text` echoes the
  server's own error line, so it is shown to meet this, or changed to);
  StackChan's `HubLinkClient` tests unchanged and green.
- Reachy: the existing `test_home_pair` cases pass against the seam; a test proves the token file is 0600 and the enrollment
  code reaches the request body but no log line; the household-CA path still trusts the test certificate.
- Architect verdict on this note; independent review of the commons and Reachy diffs.

## Backlog

- Robot identity pinning for the leased `http://` path and the household-CA `https://` path (fingerprint pinned at pairing, as
  `HubLinkClient` does for https). Owner: Reachy and commons `link`. Not started.
- Retire or merge the two token stores (commons `PairingStore`, Reachy token file) without re-pairing a robot. Not started.
