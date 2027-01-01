"""What the Home voice client shows and answers with the body (plans P1, P2, P70, P71, P82, P83).

Each is off until its line is set to 1 in agent.env. All of them happen only inside a conversation, which only a wake opens:

* AGENT_REPLY_MOOD        show the mood of a reply (also tells Home to send it)
* AGENT_SENTENCE_GESTURES one small head move per spoken sentence
* AGENT_MUSIC_DANCE       sway while music is heard
* AGENT_BODY_GAMES        "let's play the tilt game"
* AGENT_TEACH_MOVES       "learn a move", then "do my move"
"""
import asyncio
import json
import math
import os
import sys
import time

import numpy as np
from maipai_bot_host.games import tilt_quiz
from maipai_bot_host.presence import dance_beat, motor_noise, reply_shows, sentence_gesture
from maipai_bot_host.reply_tags import MOODS

MOOD_REPEAT_S = 4.0
GAME_POLL_S = 0.2
GAME_IDLE_S = 45.0
TEACH_S = 5.0
TEACH_HZ = 10.0
MOVING_S = 3.0          # after a move of ours, the motors are what the microphones hear
NOISE_FILE = os.path.expanduser("~/maipai-agent/motor-noise.json")
TAUGHT_FILE = os.path.expanduser("~/maipai-agent/taught-move.json")
GAME_LINES = {"stopped": "Okay, game over.", "idle": "I'll stop the game there."}
TEACH_LINES = {"start": "Move my head. I am watching for five seconds.", "done": "Got it. Ask me to do my move.",
               "none": "I have not learned a move yet. Ask me to learn one.",
               "failed": "I could not learn that move. Try again in a moment."}


def _on(name):
    return os.environ.get(name, "0").strip() == "1"


def _readings(state):
    """(head roll, right antenna, left antenna, yaw, pitch) in radians from the daemon's full state, or None."""
    try:
        pose, antennas = state["head_pose"], state["antennas_position"]
        return float(pose["roll"]), float(antennas[0]), float(antennas[1]), float(pose["yaw"]), float(pose["pitch"])
    except (KeyError, TypeError, ValueError, IndexError):
        return None


class HomeShows:
    def __init__(self, body, say, emit, read_state, set_motors, clock=time.monotonic):
        self.body, self.say, self.emit = body, say, emit
        self.read_state, self.set_motors, self.clock = read_state, set_motors, clock
        self.mood_on = _on("AGENT_REPLY_MOOD")
        self.gestures_on = _on("AGENT_SENTENCE_GESTURES")
        self.dance_on = _on("AGENT_MUSIC_DANCE")
        self.games_on = _on("AGENT_BODY_GAMES")
        self.teach_on = _on("AGENT_TEACH_MOVES")
        self.gesture = sentence_gesture.SentenceGesture(clock=clock)
        self.beat = dance_beat.DanceBeat() if self.dance_on else None
        self.noise = motor_noise.load_profile(NOISE_FILE) if self.dance_on else None
        self.samples = np.zeros(0, dtype=np.float32)
        self.moved_at = -MOVING_S
        self.last_mood = (None, 0.0)
        self.task = None            # the game or the teaching now running

    def capabilities(self, base):
        return tuple(base) + (("reply_mood",) if self.mood_on else ())

    def _show(self, **item):
        self.moved_at = self.clock()
        return self.body().show(item)

    def _busy(self):
        return self.task is not None and not self.task.done()

    def mood(self, name):
        if not self.mood_on or name not in MOODS or name == "neutral":
            return
        now = self.clock()
        if self.last_mood[0] == name and now - self.last_mood[1] < MOOD_REPEAT_S:
            return
        self.last_mood = (name, now)
        self.emit(f"MOOD {name}")
        self._show(kind="mood", mood=name)

    def reply(self, text):
        """One sentence Home is about to say. Returns it without its tags; shows what they asked for."""
        clean, moods = reply_shows.split_tags(text)
        for name in moods:
            self.mood(name)
        if self.gestures_on and not moods and not self._busy() and not (self.beat and self.beat.dancing):
            name, held = self.gesture.next(clean)
            if name and not held:
                self._show(kind="gesture", name=name)
        return clean

    def audio(self, block, speaking):
        """One microphone block (s16le, 16 kHz, mono). Dances while music holds; never while the robot talks."""
        if self.beat is None:
            return
        if speaking:
            self.samples = np.zeros(0, dtype=np.float32)
            self._stop_dance()
            return
        self.samples = np.concatenate([self.samples, np.frombuffer(block, "<i2").astype(np.float32) / 32768.0])
        while self.samples.size >= dance_beat.BLOCK_SAMPLES:
            piece, self.samples = self.samples[:dance_beat.BLOCK_SAMPLES], self.samples[dance_beat.BLOCK_SAMPLES:]
            now = self.clock()
            driving = self.beat.dancing or now - self.moved_at < MOVING_S
            if driving and self.noise is not None:
                piece = self.noise.subtract(piece)
            turn = self.beat.feed(piece, now=now, motors_driving=driving)
            if turn:
                self.emit(f"DANCE {turn}")
                self._show(kind="dance", on=turn == "start")

    def _stop_dance(self):
        if self.beat is not None and self.beat.dancing:
            self.beat.reset()
            self._show(kind="dance", on=False)

    def heard(self, text):
        """What the person said. Starts or stops the game, learns or plays a move; anything else is left to Home."""
        request = reply_shows.spoken_request(text)
        if request == "stop_game" and self._busy():
            self.task.cancel()
            self.say(GAME_LINES["stopped"])
        elif request == "game" and self.games_on and not self._busy():
            self.task = asyncio.ensure_future(self.play())
        elif request == "teach" and self.teach_on and not self._busy():
            self.task = asyncio.ensure_future(self.teach())
        elif request == "replay" and self.teach_on and not self._busy():
            self.replay()

    async def _state(self):
        try:
            return _readings(await asyncio.get_running_loop().run_in_executor(None, self.read_state))
        except Exception:
            return None

    async def play(self):
        """One tilt quiz: the questions are said, the head or an antenna answers."""
        quiz = tilt_quiz.TiltQuiz()
        self.body().command({"command": "hold_still", "seconds": 120.0})     # the idle sway would move the antennas
        rest = await self._state()
        if rest is None:
            return
        self.say(quiz.start())
        answered = self.clock()
        while quiz.playing:
            await asyncio.sleep(GAME_POLL_S)
            now = await self._state()
            if now is not None:
                line = quiz.feed(roll=now[0], right_antenna=now[1] - rest[1], left_antenna=now[2] - rest[2])
                if line:
                    self.say(line)
                    answered = self.clock()
            if quiz.playing and self.clock() - answered > GAME_IDLE_S:
                quiz.stop()
                self.say(GAME_LINES["idle"])

    async def teach(self):
        """Let go of the head, record it for a few seconds, hold where it was left and keep the move."""
        loop = asyncio.get_running_loop()
        self.say(TEACH_LINES["start"])
        self.body().command({"command": "hold_still", "seconds": TEACH_S + 4.0})
        rows, start = [], None
        try:
            await loop.run_in_executor(None, self.set_motors, "gravity_compensation")
            began = self.clock()
            while self.clock() - began < TEACH_S:
                now = await self._state()
                if now is not None:
                    start = start or now
                    degrees = [round(math.degrees(now[i] - start[i]), 2) for i in (3, 4, 0)]
                    rows.append([round(self.clock() - began, 2), *degrees])
                await asyncio.sleep(1.0 / TEACH_HZ)
        except Exception as exc:
            print(f"teach: {exc}", file=sys.stderr, flush=True)
            rows = []
        finally:
            self.body().command({"command": "hold_still", "seconds": 2.0})   # aim where the hand left it before the motors hold
            await loop.run_in_executor(None, self.set_motors, "enabled")
        if len(rows) < 2:
            self.say(TEACH_LINES["failed"])
            return
        with open(TAUGHT_FILE, "w", encoding="utf-8") as handle:
            json.dump(rows[::2], handle)
        self.say(TEACH_LINES["done"])

    def replay(self):
        try:
            with open(TAUGHT_FILE, encoding="utf-8") as handle:
                rows = json.load(handle)
        except (OSError, ValueError):
            self.say(TEACH_LINES["none"])
            return
        self._show(kind="frames", frames=rows)

    def end(self):
        """The conversation is over: nothing keeps playing or dancing."""
        if self._busy():
            self.task.cancel()
        self._stop_dance()
