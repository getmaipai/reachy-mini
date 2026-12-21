"""Following a face is one continuous glide, not a row of small moves with a stop after each.

Owner, 2026-12-20: the stock moves are smooth and natural; turning toward the person was incremental, slow and not fluid.
"""
import math

import home_body
import humane_move


def run(glider, goal, seconds, dt=0.01):
    path = [glider.pos]
    for _ in range(int(seconds / dt)):
        path.append(glider.step(goal, dt))
    return path


def speeds(path, dt=0.01):
    return [(b - a) / dt for a, b in zip(path, path[1:])]


def test_the_glider_arrives_smoothly_within_the_planned_limits():
    path = run(humane_move.Glider(0.0), 30.0, 3.0)
    v = speeds(path)
    assert abs(path[-1] - 30.0) < 0.3
    assert max(path) <= 30.3                                        # no overshoot
    assert max(map(abs, v)) <= humane_move.PLAN_PEAK_DEG_S + 0.5
    assert max(abs(b - a) / 0.01 for a, b in zip(v, v[1:])) <= humane_move.PLAN_ACCEL_DEG_S2 + 5


def test_a_goal_that_moves_while_it_glides_never_stops_it_on_the_way():
    glider = humane_move.Glider(0.0)
    path = []
    for i in range(150):                                            # the person keeps drifting: 0.2 s looks, 1.5 s
        path += run(glider, 10.0 + (i // 20) * 5.0, 0.01)[1:]
    v = speeds(path)
    assert min(v[30:120]) > 3.0                                     # never stops and starts again in the middle


def test_the_idle_move_follows_the_goal_without_a_new_move(monkeypatch):
    class Move:
        def __init__(self, **kwargs):
            pass

    def pose(x, y, z, roll, pitch, yaw, degrees=True):
        return (yaw, pitch)

    idle = home_body.idle_at(Move, pose, 0.0, 0.0)()
    yaws = []
    for i in range(1, 100):
        (yaw, _), _, body = idle.evaluate(i * 0.01)
        yaws.append(yaw)
    assert home_body.follow(20.0, 0.0) is True                      # the idle move is playing: it takes the goal
    bodies = []
    for i in range(100, 500):
        (yaw, _), _, body = idle.evaluate(i * 0.01)
        yaws.append(yaw)
        bodies.append(math.degrees(body))
    assert abs(yaws[-1] - 20.0) < 2.5 and abs(bodies[-1] - 20.0) < 2.5
    assert max(abs(b - a) for a, b in zip(yaws, yaws[1:])) < 0.8    # no jump between two ticks
    head_half = next(i for i, y in enumerate(yaws[99:]) if y > 10.0)
    body_half = next(i for i, b in enumerate(bodies) if b > 10.0)
    assert head_half < body_half                                    # the head leads, the body follows


def test_with_no_idle_move_playing_a_goal_is_refused(monkeypatch):
    now = [500.0]
    monkeypatch.setattr(home_body.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(home_body, "_followed_at", 400.0)
    assert home_body.follow(20.0, 0.0) is False                     # nothing reads it: queue a move as before


def test_a_face_lock_glides_the_idle_move_instead_of_queueing_a_turn(monkeypatch):
    queued = []

    class Manager:
        def clear_move_queue(self):
            queued.append("clear")

        def queue_move(self, move):
            queued.append("move")

    class Robot:
        def get_current_head_pose(self):
            return [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]

    import handling_watch
    monkeypatch.setattr(handling_watch, "blocked", lambda: False)
    monkeypatch.setattr(home_body.time, "monotonic", lambda: 500.0)
    monkeypatch.setattr(home_body, "_followed_at", 500.0)
    monkeypatch.setattr(home_body, "_goal", (0.0, 0.0))
    aim = home_body.move_head(Robot(), Manager(), 10.0, 0.0, 0.4, source="face lock")
    assert queued == [] and aim == (10.0, 0.0) and home_body._goal == (10.0, 0.0)


def test_while_it_glides_a_new_look_steers_from_where_the_head_is(monkeypatch):
    monkeypatch.setattr(home_body, "_goal", (20.0, -8.0))
    goal = home_body.face_goal(aim=(20.0, -8.0), step=(8.0, 3.0), measured=(6.0, -2.0))
    assert goal == (14.0, -8.0)                 # yaw from the head's place, so looks taken mid-glide do not add up
    settled = home_body.face_goal(aim=(20.0, -8.0), step=(8.0, 0.0), measured=(19.0, -2.0))
    assert settled == home_body.face_aim((20.0, -8.0), (8.0, 0.0), (19.0, -2.0))
