"""The shape of the robot's own moves: a turn that reads as something alive turning, and the breathing between moves.

A turn used to move head and body as one rigid block ("a person in a neck brace on a turntable", owner, 2026-12-19). Here the
head leads and arrives first, the body follows and settles after it, the head dips and leans a little into the turn, and the
antennas trail behind and swing back. Every curve speeds up and slows down along a minimum-jerk ramp and cruises between (no
jump in speed or acceleration anywhere; a pure minimum-jerk curve peaks at 1.9 times its average, which made a turn under the
60 degree limit too slow), and a move is timed so its peak stays under PLAN_PEAK_DEG_S: the governor in the daemon (governed_daemon.py, 60 degrees a second) is
the one speed limit and a planned move never reaches it, so it never has to clip one.

The breathing is Pollen's own (reachy_mini_conversation_app/moves.py, BreathingMove, read on the robot 2026-12-19): the head
rises and falls 5 mm at 0.1 Hz (six breaths a minute) and the antennas sway 15 degrees at 0.5 Hz in opposite directions,
all the time the robot is awake and idle, starting 1 s after the last move.

Pure arithmetic: degrees in, degrees out, no robot library, so it is tested as it is.
"""
import math

GOVERNOR_DEG_S = 120.0
PLAN_PEAK_DEG_S = 0.75 * GOVERNOR_DEG_S     # a planned move peaks here; the governor is the net under it
PLAN_ACCEL_DEG_S2 = 500.0                   # ... and speeds up no harder than this (the governor allows 700)
RAMP = 0.3                      # a move spends this share of its time speeding up, the same slowing down, and cruises between
MIN_TURN_S = 0.5
HEAD_SHARE = 0.7                # on a small turn the head arrives at this share of the whole move ...
BODY_START = 0.2                # ... and the body sets off at this share
NECK_LEAD_MAX_DEG = 40.0        # the head is never further ahead of the body than this while both turn
DIP_PER_DEG, DIP_MAX_DEG = 0.04, 3.0        # the head dips this much at the middle of a turn
LEAN_PER_DEG, LEAN_MAX_DEG = 0.04, 3.0      # and leans into it
TRAIL_PER_DEG, TRAIL_MAX_DEG = 0.15, 12.0   # the antennas trail behind the turn by up to this much at its fastest
SMALL_DEG = 6.0                 # under this a move is a correction (a face lock step): no dip, lean or trail

BREATH_MM, BREATH_HZ = 5.0, 0.1             # Pollen's breathing
SWAY_DEG, SWAY_HZ = 6.0, 0.2                # Pollen's 15 degrees at 0.5 Hz read as fidgeting (owner, 2026-12-20)
TIRED_SLOWER = 0.3                          # tired breathing is this much slower and a little deeper
TIRED_RATE = 0.5                            # tiredness changes no faster than this a second: no jump when someone walks in
BREATH_EASE_S = 1.0


def min_jerk(s):
    """Progress 0..1 at fraction s: starts and ends at rest with no jump in acceleration. Peaks at 1.875 times the average speed."""
    s = max(0.0, min(1.0, s))
    return s ** 3 * (10.0 - 15.0 * s + 6.0 * s * s)


GLIDE_PEAK = 1.0 / (1.0 - RAMP)             # a glide's fastest speed, as a multiple of its average
GLIDE_ACCEL = GLIDE_PEAK * 1.875 / RAMP     # and its hardest acceleration, as a multiple of distance over time squared


def _ramp_area(x):
    """The distance covered along a minimum-jerk speed ramp, up to fraction x of it (0.5 at x = 1)."""
    return x ** 6 - 3.0 * x ** 5 + 2.5 * x ** 4


def glide(s):
    """Progress 0..1 at fraction s of a move from rest to rest: a smooth ramp up, a steady cruise, a smooth ramp down."""
    s = max(0.0, min(1.0, s))
    if s < RAMP:
        return GLIDE_PEAK * RAMP * _ramp_area(s / RAMP)
    if s > 1.0 - RAMP:
        return 1.0 - GLIDE_PEAK * RAMP * _ramp_area((1.0 - s) / RAMP)
    return GLIDE_PEAK * (s - RAMP / 2.0)


def glide_speed(s):
    """The slope of glide: speed as a multiple of the average speed."""
    s = max(0.0, min(1.0, s))
    x = min(1.0, s / RAMP, (1.0 - s) / RAMP)
    return GLIDE_PEAK * min_jerk(x)


def glide_seconds(degrees, peak=PLAN_PEAK_DEG_S, accel=PLAN_ACCEL_DEG_S2):
    """The shortest glide over this many degrees that stays under the planned speed and acceleration."""
    degrees = abs(degrees)
    return max(GLIDE_PEAK * degrees / peak, math.sqrt(GLIDE_ACCEL * degrees / accel))


def carried(s, m0=0.0):
    """Like min_jerk, but setting off at m0 times the average speed (a new target while the head is already moving that way)."""
    s = max(0.0, min(1.0, s))
    return m0 * s + (10.0 - 6.0 * m0) * s ** 3 + (8.0 * m0 - 15.0) * s ** 4 + (6.0 - 3.0 * m0) * s ** 5


def carried_speed(s, m0=0.0):
    """The slope of carried: speed as a multiple of the average speed."""
    s = max(0.0, min(1.0, s))
    return m0 + 3.0 * (10.0 - 6.0 * m0) * s ** 2 + 4.0 * (8.0 * m0 - 15.0) * s ** 3 + 5.0 * (6.0 - 3.0 * m0) * s ** 4


def _hump(s):
    """0 at both ends, 1 in the middle, no speed at either end."""
    return math.sin(math.pi * max(0.0, min(1.0, s))) ** 2


def _lead_share(head_share, body_start):
    """The largest gap between head and body, as a share of the turn, for these two timings."""
    return max(glide(i / 200.0 / head_share) - glide((i / 200.0 - body_start) / (1.0 - body_start)) for i in range(201))


class Turn:
    """One move of head and body from where they are to a new direction. at(t) gives the pose t seconds in."""

    def __init__(self, yaw0, yaw1, pitch0, pitch1, body0, body1, seconds=0.0, speed0=0.0, peak=PLAN_PEAK_DEG_S):
        self.yaw0, self.pitch0, self.body0 = yaw0, pitch0, body0
        self.d_yaw, self.d_pitch, self.d_body = yaw1 - yaw0, pitch1 - pitch0, body1 - body0
        size = abs(self.d_yaw)
        # A wide turn gives the head less of a start, so the neck is never twisted past NECK_LEAD_MAX_DEG.
        k, lead = 1.0, _lead_share(HEAD_SHARE, BODY_START) * abs(self.d_body)
        if lead > NECK_LEAD_MAX_DEG:
            k = NECK_LEAD_MAX_DEG / lead
        if abs(self.d_body) < 1.0:
            k = 0.0 if size < SMALL_DEG else 1.0            # the body stays: the head simply takes the whole time
            self.head_share, self.body_start = (1.0, 0.0) if size < SMALL_DEG else (HEAD_SHARE + (1 - HEAD_SHARE) * 0.5, 0.0)
        else:
            self.head_share, self.body_start = 1.0 - (1.0 - HEAD_SHARE) * k, BODY_START * k
        head_s = max(MIN_TURN_S * self.head_share, glide_seconds(size, peak), glide_seconds(self.d_pitch, peak))
        body_s = glide_seconds(self.d_body, peak)
        # The time asked for is the head's: a slow look about stays as slow as asked, and the body's follow-through comes on top.
        self.seconds = max(seconds / self.head_share, head_s / self.head_share, body_s / (1.0 - self.body_start))
        self.head_s = self.seconds * self.head_share        # when the head arrives
        self.body_from = self.seconds * self.body_start     # when the body sets off; it arrives at the end
        self.m0 = 0.0
        if speed0 * self.d_yaw > 0 and size >= 1.0:         # already moving that way: carry the speed on, no stop and start
            # The usual time, never one worked out from the speed: a head all but stopped gave 683 s (robot, 2026-12-20).
            self.head_s = max(seconds, 1.875 * size / peak, glide_seconds(self.d_pitch, peak))
            self.m0 = abs(speed0) * self.head_s / size
            if self.m0 > 2.0:                               # faster than this move would go: shorten it to the speed it has
                self.head_s, self.m0 = 2.0 * size / abs(speed0), 2.0
            self.seconds = max(self.head_s, self.body_from + body_s)
        flourish = 0.0 if size < SMALL_DEG else 1.0
        self.dip = flourish * min(DIP_MAX_DEG, DIP_PER_DEG * size)
        self.lean = flourish * math.copysign(min(LEAN_MAX_DEG, LEAN_PER_DEG * size), self.d_yaw)
        self.trail = flourish * math.copysign(min(TRAIL_MAX_DEG, TRAIL_PER_DEG * size), self.d_yaw)

    def at(self, t):
        """(head yaw, head pitch, head roll, body yaw, antenna trail), degrees, t seconds into the move."""
        t = max(0.0, min(self.seconds, t))
        head = 1.0 if self.head_s <= 0 else min(1.0, t / self.head_s)
        body = 1.0 if self.seconds <= self.body_from else max(0.0, (t - self.body_from) / (self.seconds - self.body_from))
        going = self.m0 > 0.0                                                   # set off at speed: the carried curve
        speed = (carried_speed(head, self.m0) / 1.875 if going else glide_speed(head) / GLIDE_PEAK) if head < 1.0 else 0.0
        settle = _hump((t - self.head_s) / (self.seconds - self.head_s)) if self.head_s < t < self.seconds else 0.0
        return (self.yaw0 + self.d_yaw * (carried(head, self.m0) if going else glide(head)),
                self.pitch0 + self.d_pitch * glide(head) + self.dip * _hump(head),
                self.lean * _hump(head),
                self.body0 + self.d_body * glide(body),
                -self.trail * min(1.0, speed) + 0.35 * self.trail * settle)     # trail behind, then one soft swing past rest

    def head_speed(self, t):
        """The head's yaw speed in degrees a second at t, signed; 0 once it has arrived."""
        if self.head_s <= 0 or t < 0 or t >= self.head_s:
            return 0.0
        s = t / self.head_s
        return self.d_yaw * (carried_speed(s, self.m0) if self.m0 > 0.0 else glide_speed(s)) / self.head_s


FOLLOW_RATE = 7.0               # how eagerly a followed goal is chased (1/s); 2 / rate = 0.29 s behind a moving one
BODY_FOLLOW_RATE = 3.5          # the body is lazier than the head, so the head leads


class Glider:
    """One joint chasing a goal that may move at any moment: speed is continuous, it never overshoots and never passes the
    planned limits. A critically damped spring, so a new goal mid-way bends the motion instead of restarting it."""

    def __init__(self, pos, rate=FOLLOW_RATE):
        self.pos, self.speed, self.rate = float(pos), 0.0, rate

    def step(self, goal, dt):
        if dt > 0:
            accel = self.rate * self.rate * (goal - self.pos) - 2.0 * self.rate * self.speed
            accel = max(-PLAN_ACCEL_DEG_S2, min(PLAN_ACCEL_DEG_S2, accel))
            self.speed = max(-PLAN_PEAK_DEG_S, min(PLAN_PEAK_DEG_S, self.speed + accel * dt))
            self.pos += self.speed * dt
        return self.pos


class Breath:
    """Pollen's idle breathing, eased in over a second and faded out and in when told to rest or carry on."""

    def __init__(self):
        self.level, self.at_t = 0.0, None
        self.tired, self._breaths, self._sways = 0.0, None, None

    def at(self, t, alive=True, tired=0.0):
        """(head lift in meters, antenna sway in radians) t seconds after the move before it ended; tired is 0 to 1."""
        dt = 0.0 if self.at_t is None else max(0.0, min(0.1, t - self.at_t))
        self.at_t = t
        want = 1.0 if alive else 0.0
        self.level += max(-dt / BREATH_EASE_S, min(dt / BREATH_EASE_S, want - self.level))
        self.tired += max(-dt * TIRED_RATE, min(dt * TIRED_RATE, tired - self.tired))
        pace = 1.0 - TIRED_SLOWER * self.tired              # phase is added up, so a change of pace never jumps
        if self._breaths is None:
            self._breaths, self._sways = BREATH_HZ * t, SWAY_HZ * t
        else:
            step = max(0.0, t - self._last)
            self._breaths += step * BREATH_HZ * pace
            self._sways += step * SWAY_HZ * pace
        self._last = t
        ease = min_jerk(self.level)
        return (ease * BREATH_MM * (1.0 + 0.4 * self.tired) / 1000.0 * math.sin(2 * math.pi * self._breaths),
                ease * math.radians(SWAY_DEG) * (1.0 - 0.6 * self.tired) * math.sin(2 * math.pi * self._sways))
