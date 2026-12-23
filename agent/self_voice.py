"""Item 8 of the bot defense list: the robot never takes its own voice, or a replay of it, for a person.

The Player hands every block it plays to `played`. The microphone loop hands every processed block to `heard`. Both are
reduced to a coarse picture of the sound (the log energy in six speech bands per 20 ms), kept for 10 s of what was
played, and compared over the last half second with a small delay search for the room and the sound card. A close
match marks the stretch as the robot's own voice (`self_voice`) for a moment after it ends. Nothing is kept that
could be played back: six numbers per 20 ms, in memory only.

The caller then sends silence in place of that stretch, so no ask reaches Home, and sends its evidence as not confirmed.
"""
import numpy as np

RATE = 16000
FRAME = 320                         # 20 ms
KEEP_S = 10.0                       # how much of the robot's own output is remembered
WINDOW = 12                         # frames compared (0.24 s)
MAX_LAG = 40                        # frames of delay searched (0.8 s): sound card buffer plus the room
MATCH = 0.85                        # Pearson correlation of the band pictures that counts as the same sound
HANGOVER_S = 0.6                    # the stretch stays flagged this long after the last matching block
MIN_RMS = 60.0                      # quieter than this is not speech worth guarding
EDGES_HZ = (100, 300, 600, 1000, 1800, 3200, 7000)
_BINS = np.fft.rfftfreq(FRAME, 1 / RATE)
_BANDS = [(_BINS >= low) & (_BINS < high) for low, high in zip(EDGES_HZ, EDGES_HZ[1:])]
_WINDOW = np.hanning(FRAME)


def picture(block):
    """Six band log energies of one 20 ms block, or None when it is the wrong size."""
    samples = np.asarray(block, dtype="float32")
    if samples.size != FRAME:
        return None
    power = np.abs(np.fft.rfft(samples * _WINDOW)) ** 2
    return np.log10(np.array([power[band].sum() for band in _BANDS]) + 1.0)


def rms(block):
    samples = np.asarray(block, dtype="float32")
    return float(np.sqrt(np.mean(samples * samples))) if samples.size else 0.0


class SelfVoiceGuard:
    def __init__(self):
        self.out = {}               # frame slot -> picture of what was played then
        self.mic = []               # (slot, picture, loud) of the last WINDOW microphone blocks
        self.until = -1.0           # flagged until this time
        self.last_slot = None

    @staticmethod
    def slot(now):
        return int(round(now * 1000 / 20))

    def played(self, block, now):
        """One block went to the speaker at `now`."""
        pic = picture(block)
        if pic is None:
            return
        slot = self.slot(now)
        self.out[slot] = pic
        if len(self.out) > KEEP_S * 50 + 100:
            for old in [s for s in self.out if s < slot - KEEP_S * 50]:
                del self.out[old]

    def heard(self, block, now):
        """One processed microphone block at `now`. True while the stretch is the robot's own voice."""
        pic = picture(block)
        if pic is None:
            return self.active(now)
        slot = self.slot(now)
        self.mic.append((slot, pic, rms(block) >= MIN_RMS))
        del self.mic[:-WINDOW]
        if len(self.mic) == WINDOW and all(loud for _, _, loud in self.mic[-8:]) and self._matches():
            self.until = now + HANGOVER_S
        return self.active(now)

    def active(self, now):
        return now <= self.until

    def _matches(self):
        mic = np.array([pic for _, pic, _ in self.mic])
        mic = mic - mic.mean(axis=0)
        norm = np.linalg.norm(mic)
        if norm < 1e-6:
            return False
        for lag in range(MAX_LAG + 1):
            frames = [self.out.get(slot - lag) for slot, _, _ in self.mic]
            if any(frame is None for frame in frames):
                continue
            ours = np.array(frames)
            ours = ours - ours.mean(axis=0)
            other = np.linalg.norm(ours)
            if other < 1e-6:
                continue
            if float((mic * ours).sum() / (norm * other)) >= MATCH:
                return True
        return False
