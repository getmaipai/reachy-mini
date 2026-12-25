#!/usr/bin/env python3
# Intent: Pair Reachy with Home over the quick-connect code; the robot's Home voice client (home_client.py) redeems the saved token.
"""Pairing with MaiPai Home: ask Home for a code, wait for approval, save the device token for this user only."""
from __future__ import annotations

import argparse
import os
import ssl
import sys
import time
import urllib.error
from pathlib import Path

import home_ports
from maipai_bot_host.link import pairing_flow, plain_sender

URL_ENV = 'AGENT_HOME_URL'   # agent.env on the robot; HOME_URL is still read for the Mac bridge
OLD_URL_ENV = 'HOME_URL'
LABEL = 'Reachy'
POLL_INTERVAL_S = pairing_flow.POLL_INTERVAL_S
TIMEOUT_S = 600
HTTP_TIMEOUT_S = 10
TOKEN_NAME = 'reachy-duplex-token'
CA_ENV = 'AGENT_HOME_CA'     # the household certificate, when Home is reached over https
AGENT_ENV = Path(__file__).with_name('agent.env')


def setting(name: str) -> str:
    """An exported setting, else the same line from agent.env beside this file."""
    value = os.environ.get(name, '').strip()
    if value or not AGENT_ENV.is_file():
        return value
    for line in AGENT_ENV.read_text().splitlines():
        key, found, raw = line.partition('=')
        if found and key.strip() == name:
            value = raw.strip().strip('"')
    return value


def ssl_context() -> ssl.SSLContext | None:
    """Trust the household certificate named by AGENT_HOME_CA, for calls to Home only."""
    path = setting(CA_ENV)
    if not path:
        return None
    try:
        context = ssl.create_default_context(cafile=os.path.expanduser(path))
        # Home's household certificates carry no Authority Key Identifier, which Python 3.13 rejects in strict mode.
        # The chain and the address are still checked.
        context.verify_flags &= ~ssl.VERIFY_X509_STRICT
        return context
    except (OSError, ssl.SSLError) as exc:
        raise RuntimeError(f'could not read the Home certificate {path} ({exc}); download it from Home again and '
                           f'point {CA_ENV} at it') from exc


# What a fault says when Home itself is gone (not a pairing or settings mistake): no connection, or a 5xx from a half-up Home.
UNREACHABLE = (*pairing_flow.UNREACHABLE_PREFIXES, 'Home refused the voice connection (5', 'Home refused the check-in (5')


def unreachable(why: str) -> bool:
    return why.startswith(UNREACHABLE)


def home_url() -> str:
    """Where Home listens, from AGENT_HOME_URL (or the older HOME_URL), without a trailing slash."""
    value = (os.environ.get(URL_ENV, '').strip() or os.environ.get(OLD_URL_ENV, '').strip()
             or setting(URL_ENV)).rstrip('/')
    if not value:
        raise RuntimeError(f'{URL_ENV} is not set; point it at Home with export {URL_ENV}=http://192.0.2.20:8787 '
                           'and retry')
    return value


def token_path() -> Path:
    """Where the device token lives: ~/.config/maipai/reachy-duplex-token."""
    return Path.home() / '.config' / 'maipai' / TOKEN_NAME


def _call(base: str, step):
    """Run one step of the shared pairing flow, turning a network fault into a plain-words error. The flow's own errors are already
    plain words and carry the route and status, never a response body."""
    try:
        return step(plain_sender.make_sender(ssl_context()))
    except urllib.error.URLError as exc:
        raise RuntimeError(f'could not reach Home at {base} ({exc.reason}); check the address in {URL_ENV} and retry') from exc
    except OSError as exc:
        raise RuntimeError(f'could not reach Home at {base} ({exc}); check the address in {URL_ENV} and retry') from exc


# What Reachy has, in the spec's capability words: Home gives a robot only the routes of the capabilities it declares
# (an empty list got 403 on the voice route). Reachy has a microphone, a speaker and a camera.
CAPABILITIES = ['mic', 'speaker', 'camera']


def _control(base: str) -> str:
    return home_ports.HomePorts(base).base_for('control')


def request_code(base: str | None = None, enrollment_code: str = '') -> dict:
    """Ask Home for a pairing code: {'code', 'poll_token'}. An enrollment code from Add a robot rides along as
    pairing_secret, which Home matches to the hosted robot it made, so no one has to approve the request."""
    target = base or home_url()
    control = _control(target)
    code, poll_token = _call(target, lambda send: pairing_flow.request_code(
        send, control, label=LABEL, capabilities=CAPABILITIES, pairing_secret=enrollment_code or None, timeout=HTTP_TIMEOUT_S))
    return {'code': code, 'poll_token': poll_token}


def wait_for_approval(base: str | None, poll_token: str, sleep=time.sleep, timeout_s: float = TIMEOUT_S,
                      now=time.monotonic) -> str:
    """Poll every two seconds until Home approves the code, then return the device token."""
    target = base or home_url()
    control = _control(target)
    return _call(target, lambda send: pairing_flow.wait_for_approval(
        send, control, poll_token, timeout_s=timeout_s, interval_s=POLL_INTERVAL_S, timeout=HTTP_TIMEOUT_S, sleep=sleep, monotonic=now))


def _no_pinning(_base: str) -> None:
    """The identity hook the shared flow requires. This robot has no pinning yet: its trust is the household certificate
    (AGENT_HOME_CA) for https and the tailnet for the leased http address. Pinning is a backlog item of
    docs/design/home-pair-commons.md; until then this says so instead of leaving the check out."""


def session_cookie(base: str | None = None, device_token: str = '') -> str:
    """Trade the device token for the session cookie, as a name=value pair."""
    target = base or home_url()
    control = _control(target)
    reply = _call(target, lambda send: pairing_flow.redeem(send, control, device_token, _no_pinning, timeout=HTTP_TIMEOUT_S))
    return pairing_flow.cookie_line(reply)


def save_token(device_token: str, path: Path | None = None) -> Path:
    """Write the device token to the config folder, readable by this user only."""
    target = path or token_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(device_token)
    target.chmod(0o600)
    return target


def keep_backup(path: Path) -> Path | None:
    """Copy a file that is about to be replaced to <name>.bak (same mode, this user only); None when there is nothing to keep."""
    if not path.is_file():
        return None
    backup = path.with_name(path.name + '.bak')
    backup.write_bytes(path.read_bytes())
    backup.chmod(0o600)
    return backup


def pending_path() -> Path:
    """Where an approved token waits until Home accepts it: the token file name plus .new."""
    path = token_path()
    return path.with_name(path.name + '.new')


def promote(base: str, address: str | None = None) -> None:
    """Redeem the waiting token; only when Home accepts it replace the old token (kept as .bak) and the address."""
    pending = pending_path()
    new_token = read_token(pending)
    try:
        session_cookie(base, new_token)
    except RuntimeError as exc:
        raise RuntimeError(f'{exc}. The new token is kept in {pending}, the old token and settings are unchanged; fix that, '
                           'then run home_pair.py --promote') from exc
    old_token = keep_backup(token_path())
    path = save_token(new_token)
    pending.unlink(missing_ok=True)
    print(f'token saved to {path}' + (f' (the previous one is kept as {old_token})' if old_token else ''), flush=True)
    if address:
        old_env = keep_backup(AGENT_ENV)
        print(f'address saved to {save_home_url(base)}; restart the Agent to use it'
              + (f' (the previous settings are kept as {old_env})' if old_env else ''), flush=True)


def read_token(path: Path | None = None) -> str:
    """The saved device token, or what to do when nothing was saved yet."""
    target = path or token_path()
    if not target.is_file():
        raise RuntimeError(f'{target} holds no token yet; run home_pair.py once to pair with Home, then retry')
    value = target.read_text().strip()
    if not value:
        raise RuntimeError(f'{target} is empty; run home_pair.py once to pair with Home, then retry')
    return value


def leased_url(address: str, control_port: int) -> str:
    """The control address Add a robot hands out (the shared pairing_flow.leased_url, with this tool's flag names)."""
    try:
        return pairing_flow.leased_url(address, control_port)
    except ValueError as exc:
        raise RuntimeError(str(exc).replace('the address wants', '--address wants').replace('the control port', '--control-port')) from exc


def save_home_url(url: str, path: Path | None = None) -> Path:
    """Put AGENT_HOME_URL=<url> in agent.env (replacing the old line), so the Agent talks to the leased address."""
    target = path or AGENT_ENV
    lines = target.read_text().splitlines() if target.is_file() else []
    kept = [line for line in lines if line.partition('=')[0].strip() != URL_ENV]
    target.write_text('\n'.join(kept + [f'{URL_ENV}={url}']) + '\n')
    return target


def main(argv: list[str] | None = None) -> int:
    """Print the code, wait for approval, save the token; --cookie redeems it and prints the cookie line."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cookie', action='store_true',
                        help='redeem the saved token and print only the cookie line')
    parser.add_argument('--promote', action='store_true',
                        help='redeem the token that waits in the .new file and, when Home accepts it, make it the token')
    parser.add_argument('--code', help="the one-time enrollment code from Add a robot ('-' reads it from stdin, so it "
                                       'stays out of the process list)')
    parser.add_argument('--address', help='the hub address from Add a robot (needs --code and --control-port)')
    parser.add_argument('--control-port', type=int, help='the control port from Add a robot (needs --address)')
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    try:
        if args.promote:
            if args.address or args.control_port:
                if not (args.address and args.control_port):
                    raise RuntimeError('--address and --control-port go together; copy both from Add a robot and retry')
                promote(leased_url(args.address, args.control_port), args.address)
            else:
                promote(home_url(), None)
            return 0
        enrollment = (sys.stdin.readline().strip() if args.code == '-' else (args.code or '').strip())
        if args.address or args.control_port:
            if not (args.address and args.control_port and enrollment):
                raise RuntimeError('--address, --control-port and --code go together; copy all three from Add a robot '
                                   'and retry')
            base = leased_url(args.address, args.control_port)
        else:
            base = home_url()
        if args.cookie:
            print(session_cookie(base, read_token()), flush=True)
            return 0
        issued = request_code(base, enrollment)
        if enrollment:
            print('enrollment code accepted; Home pairs this robot without an approval', flush=True)
        else:
            print(f"code {issued['code']}", flush=True)
            print('approve it in Home', flush=True)
        device_token = wait_for_approval(base, issued['poll_token'])
        # Home hands the token out once, so keep it before anything else can fail.
        pending = save_token(device_token, pending_path())
        print(f'Home approved this robot; the new token waits in {pending}', flush=True)
        promote(base, args.address)
    except RuntimeError as exc:
        print(str(exc), flush=True)
        raise SystemExit(1) from exc
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
