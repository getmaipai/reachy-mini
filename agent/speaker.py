"""The one owner of the speaker. Every sound the kit makes asks here first; two sounds never play at once.

Priority, highest first: SAFETY (help lines), CUT_IN (the carry line: an answer to a hand cannot wait), HOME (Home's spoken turn),
OTHER (cues and canned lines). A CUT_IN sound takes the speaker from HOME or OTHER at once and never from SAFETY.
A claim is refused while a live lease of equal or higher priority exists, so a lower sound is dropped, never mixed.
SAFETY asks a HOME lease to stop (its holder polls Lease.valid) and plays once that lease is released.
The lease is a small JSON file under a flock, because Home's voice runs in its own process (home_client.py).
"""
import fcntl
import json
import os
import time

SAFETY, CUT_IN, HOME, OTHER = 3, 2.5, 2, 1
PATH = os.environ.get("AGENT_SPEAKER_LEASE", "/tmp/maipai-speaker.json")
SAFETY_WAIT_S = 1.5         # a safety line waits this long for Home to let go
CUT_IN_WAIT_S = 0.06        # a cut-in waits only this long for Home to see the stop, then takes the speaker anyway


def _alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except OSError:
        return True


class Lease:
    def __init__(self, speaker, token):
        self.speaker, self.token = speaker, token

    def valid(self):
        """False once a higher-priority sound asked this one to stop, or the lease ran out."""
        cur = self.speaker._read()
        return bool(cur and cur.get("token") == self.token and not cur.get("stop"))

    def renew(self, ttl):
        self.speaker._update(self.token, lambda cur: cur.update(until=self.speaker.clock() + ttl))

    def release(self):
        self.speaker._release(self.token)


class Speaker:
    def __init__(self, path=PATH, clock=time.time, pid_alive=_alive):
        self.path, self.clock, self.pid_alive = path, clock, pid_alive
        self._n = 0

    def _locked(self, fn):
        fd = os.open(self.path + ".lock", os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            return fn()
        finally:
            os.close(fd)

    def _read(self):
        try:
            with open(self.path) as f:
                cur = json.load(f)
        except (OSError, ValueError):
            return None
        if cur.get("until", 0) <= self.clock() or not self.pid_alive(cur.get("pid", 0)):
            return None
        return cur

    def _write(self, cur):
        tmp = self.path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(cur, f)
        os.replace(tmp, self.path)

    def claim(self, prio, ttl, name="", take=False):
        """A Lease when the speaker is free, else None (the sound is dropped). SAFETY or CUT_IN over a lower sound asks it to stop;
        take=True then takes the speaker from that lower sound without waiting for it to let go."""
        def go():
            cur = self._read()
            if cur is not None:
                lower = prio > cur["prio"] and prio >= CUT_IN
                if lower and not take:
                    cur["stop"] = True
                    self._write(cur)
                if not (lower and take):
                    return None
            self._n += 1
            token = f"{os.getpid()}-{self._n}-{self.clock()}"
            self._write({"prio": prio, "pid": os.getpid(), "name": name, "token": token, "until": self.clock() + ttl})
            return Lease(self, token)
        return self._locked(go)

    def _update(self, token, fn):
        def go():
            cur = self._read()
            if cur and cur.get("token") == token:
                fn(cur)
                self._write(cur)
        self._locked(go)

    def _release(self, token):
        def go():
            cur = self._read()
            if cur and cur.get("token") == token and os.path.exists(self.path):
                os.remove(self.path)
        self._locked(go)

    def busy(self):
        return self._read() is not None

    def holder_prio(self):
        """The priority of the live lease, or None when the speaker is free."""
        cur = self._read()
        return cur["prio"] if cur else None

    def play(self, prio, name, fn, ttl=10, sleep=time.sleep):
        """Run fn (which plays the sound and returns when it ends) holding the speaker. False when it was dropped."""
        lease = self.claim(prio, ttl, name)
        if lease is None and prio == CUT_IN:
            held = self.holder_prio()
            if held is not None and held < CUT_IN:
                if held == HOME:
                    sleep(CUT_IN_WAIT_S)         # Home's player checks its lease every few milliseconds and stops writing sound
                lease = self.claim(prio, ttl, name, take=True)
        if lease is None and prio == SAFETY:
            waited = 0.0
            while lease is None and waited < SAFETY_WAIT_S:
                sleep(0.1)
                waited += 0.1
                lease = self.claim(prio, ttl, name)
        if lease is None:
            return False
        try:
            fn()
        finally:
            lease.release()
        return True


DEFAULT = Speaker()
