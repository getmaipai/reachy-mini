"""Offline speech clips announce pairing codes safely and in order."""

import threading

from maipai_bot_host.link.store import PairingStore
from maipai_bot_host.speech import offline_clips as clips

from maipai_body.app import _build_link_stack
from tests.ladder_fakes import FakeSpeaker


def test_a_code_that_arrives_before_the_speaker_is_spoken_on_attach():
    speaker = FakeSpeaker()
    done = threading.Event()
    announcer = clips.CodeAnnouncer(on_spoken=done.set)
    announcer.current_code = lambda: "K7M2"
    announcer("K7M2")
    assert speaker.said == []

    announcer.attach(speaker)

    assert done.wait(3.0)
    assert speaker.said == [clips.compose_pairing_code("K7M2")]


def test_a_code_already_gone_is_not_spoken_on_attach():
    speaker = FakeSpeaker()
    announcer = clips.CodeAnnouncer()
    announcer.current_code = lambda: None
    announcer("K7M2")
    announcer.attach(speaker)
    announcer.join(3.0)
    assert speaker.said == []


def test_successive_codes_play_serially_and_skip_superseded_pending_code():
    started = threading.Event()
    release = threading.Event()

    class BlockingSpeaker(FakeSpeaker):
        def __init__(self):
            super().__init__()
            self.active = 0
            self.max_active = 0
            self.lock = threading.Lock()

        def say(self, clip_ids, *, stop_event=None):
            with self.lock:
                self.active += 1
                self.max_active = max(self.max_active, self.active)
                self.said.append(clip_ids)
            try:
                if clip_ids == clips.compose_pairing_code("K7M2"):
                    started.set()
                    assert release.wait(3.0)
                return True
            finally:
                with self.lock:
                    self.active -= 1

    current = [None]
    speaker = BlockingSpeaker()
    announcer = clips.CodeAnnouncer()
    announcer.current_code = lambda: current[0]
    announcer.attach(speaker)
    current[0] = "K7M2"
    announcer("K7M2")
    assert started.wait(3.0)
    current[0] = "P4Q5"
    announcer("P4Q5")
    current[0] = "R6S7"
    announcer("R6S7")
    release.set()
    announcer.join(3.0)
    assert speaker.said == [clips.compose_pairing_code("K7M2"), clips.compose_pairing_code("R6S7")]
    assert speaker.max_active == 1


def test_an_unspeakable_code_or_missing_clips_never_raise():
    announcer = clips.CodeAnnouncer()
    announcer.attach(FakeSpeaker(available=set()))
    announcer("K7M2")
    announcer.attach(FakeSpeaker())
    announcer("not a code!")
    announcer.join(3.0)


def test_the_link_stack_hands_its_code_announcer_to_the_pairing_lifecycle(tmp_path):
    stack = _build_link_stack(PairingStore(tmp_path / "pairing.json"), object(), discover=lambda timeout_s: None, sleep_after_s=600.0)
    assert stack.link._on_code is stack.announcer
    assert stack.announcer.current_code() is None
