"""Three opt-in extras, all off unless agent.env sets them to 1: wordless chirps (AGENT_CHIRPS), antenna gestures
while the antennas move (AGENT_ANTENNA_GESTURES) and a mood from the surroundings (AGENT_SURROUNDINGS_MOOD).

The rules are shared (maipai_bot_host: speech/chirps and earcon_rules, presence/antenna_gestures, companion_state/mood).
This file only holds this robot's side of each. A shared part is imported only when its extra is on."""
import os

GESTURE_POLL_S = 0.1      # how often the antennas are read for gestures while awake
GESTURE_PATH = "/api/state/full?with_antenna_positions=true&with_target_antenna_positions=true&with_control_mode=true"
LOUD_FOR_S = 60.0         # a short loud sound counts as a noisy room for this long


class Chirps:
    """Which chirp may sound now. Only events a person caused sound: the robot never chirps at them by itself."""

    def __init__(self, folder, write_wav):
        from maipai_bot_host.speech import chirps
        from maipai_bot_host.speech.earcon_rules import ChimeGate, EarconRules

        self.chirps, self.folder, self.write_wav = chirps, folder, write_wav
        self.rules = EarconRules(earcons=tuple(chirps.SOUNDS), night_ok=frozenset(), safety=frozenset(),
                                 chime_allowed=frozenset({"hello", "purr"}))
        self.gate = ChimeGate(self.rules)

    def wav(self, event, *, quiet, night):
        """The sound file name for this event, written on first use, or None when it may not sound now."""
        from maipai_bot_host.speech.earcon_rules import refusal

        sound = self.chirps.sound_for(event)
        if sound is None or refusal(self.rules, sound, muted=quiet, enabled=True, night=night, night_allowed=False):
            return None
        if self.gate.check(sound):
            return None
        name = f"chirp-{sound}.wav"
        path = os.path.join(self.folder, name)
        if not os.path.exists(path):
            os.makedirs(self.folder, exist_ok=True)
            self.write_wav(path, self.chirps.render(sound).tolist(), self.chirps.RATE)
        return name


class Gestures:
    """A push, double, hold or both on the antennas, compared with what the robot is telling them to do."""

    def __init__(self):
        from maipai_bot_host.hal.seam import AntennaPositions
        from maipai_bot_host.presence.antenna_gestures import AntennaGestures

        self.positions, self.new = AntennaPositions, AntennaGestures
        self.detector = self.new()

    def reset(self):
        self.detector = self.new()

    def update(self, state, now):
        """One daemon state reading (antennas are [right, left] in radians); a gesture or None."""
        present, target = state.get("antennas_position"), state.get("target_antennas_position")
        if state.get("control_mode") != "enabled" or not present or not target:
            self.reset()      # limp or unknown antennas have no command to compare with
            return None
        return self.detector.update(self.positions(left=target[1], right=target[0]),
                                    self.positions(left=present[1], right=present[0]), now_s=now)


class Surroundings:
    """Light, noise and a low battery lean a stored mood; it fades by itself."""

    def __init__(self, path):
        from maipai_bot_host.companion_state.mood import DARK_EV, MoodState

        self.mood, self.dark_ev = MoodState(path), DARK_EV
        self.room_ev = None
        self.loud_at = None

    def loud(self, now):
        self.loud_at = now

    def dark(self):
        return self.room_ev is not None and self.room_ev >= self.dark_ev

    def tick(self, now, room_ev, battery_low):
        """One report. room_ev is None when the camera is not streaming. Nothing to say writes nothing."""
        self.room_ev = room_ev
        loud = self.loud_at is not None and now - self.loud_at < LOUD_FOR_S
        if loud or battery_low or self.dark():
            self.mood.surroundings(room_ev=room_ev, loud=loud, battery_low=battery_low)

    def sleepy(self):
        return self.mood.sleepy()
