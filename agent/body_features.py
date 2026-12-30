"""The body helper's switches, as Home last set them.

Kept apart from home_client.py so that the supervisor (agent_service.py) can remember a setting without loading the voice
client. home_client.BodyFeatures is this class plus the helper process.
"""
import os


class BodyFeatures:
    gaze_interest = False      # robot.gaze_interest (HUM-95), kept across helper restarts: look only at detected things

    hand_gestures = False      # robot.hand_gestures (HUM-95), kept the same way
    smile_reflex = False       # robot.perception.attributes with continual vision, default off

    # robot.wake.stare and its sensitivity: agent.env at start, then whatever Home says
    stare = (os.environ.get("AGENT_WAKE_STARE") == "1", os.environ.get("AGENT_WAKE_STARE_SENSITIVITY") or "medium")
    camera_off = False         # robot.vision is none: no look detector whatever the switch says
    follow_gaze = None         # robot.follow_gaze (HUM-84): the last line for the helper, kept across restarts
