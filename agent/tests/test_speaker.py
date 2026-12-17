"""One speaker owner: priority order, never two voices at once, a lower sound is dropped."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import speaker  # noqa: E402


class Clock:
    t = 100.0

    def __call__(self):
        return self.t


def owner(tmp_path, clock=None):
    return speaker.Speaker(str(tmp_path / "lease.json"), clock=clock or Clock(), pid_alive=lambda pid: True)


def test_a_free_speaker_is_given_and_a_second_equal_sound_is_dropped(tmp_path):
    s = owner(tmp_path)
    first = s.claim(speaker.OTHER, 5, "cue")
    assert first and not s.claim(speaker.OTHER, 5, "carry")
    first.release()
    assert s.claim(speaker.OTHER, 5, "carry")


def test_home_turn_beats_other_and_other_is_dropped_while_home_speaks(tmp_path):
    s = owner(tmp_path)
    home = s.claim(speaker.HOME, 5, "home")
    assert home and not s.claim(speaker.OTHER, 5, "carry")
    assert s.busy()


def test_a_lower_sound_never_takes_a_higher_one(tmp_path):
    s = owner(tmp_path)
    assert s.claim(speaker.SAFETY, 5, "help")
    assert not s.claim(speaker.HOME, 5, "home")


def test_safety_preempts_home_and_home_sees_it_must_stop(tmp_path):
    s = owner(tmp_path)
    home = s.claim(speaker.HOME, 30, "home")
    assert home.valid()
    safety = s.claim(speaker.SAFETY, 5, "help")
    assert safety is None and not home.valid()      # asked to stop; the line plays once the lease is free
    home.release()
    assert s.claim(speaker.SAFETY, 5, "help")


def test_a_lease_expires_and_a_dead_owner_frees_the_speaker(tmp_path):
    clock = Clock()
    s = owner(tmp_path, clock)
    s.claim(speaker.HOME, 5, "home")
    clock.t += 6
    assert s.claim(speaker.OTHER, 5, "cue")
    dead = speaker.Speaker(str(tmp_path / "lease.json"), clock=clock, pid_alive=lambda pid: False)
    assert dead.claim(speaker.HOME, 5, "home")


def test_play_runs_the_sound_only_when_the_speaker_is_free(tmp_path):
    s = owner(tmp_path)
    played = []
    assert s.play(speaker.OTHER, "a", lambda: played.append("a"), ttl=5)
    lease = s.claim(speaker.HOME, 5, "home")
    assert not s.play(speaker.OTHER, "b", lambda: played.append("b"), ttl=5)
    assert played == ["a"]
    lease.release()
