"""Home's wordless gesture command (notify_gesture), the robot seam: ask the body for the cue the shared rule picked, and log one line.

The names and the hold reasons are commons `maipai_bot_host.presence.notify_gesture` (capability motion). Here only the facts about this
robot go in (asleep, handled, fallen, quiet hours) and the body gets the cue by name; home_body plays it and logs `gesture: <cue> ran`."""
from maipai_bot_host.presence import notify_gesture as _shared

CUES = _shared.CUES


def handle(payload, send, asleep, handled, faulted, quiet, log):
    """Answer a notify_gesture: {"result": "ran"} when the body was asked, else {"result": "held:<why>"}. Never raises."""
    cue, why = _shared.decide(payload, has_body=send is not None, asleep=asleep, handled=handled, faulted=faulted, quiet_hours=quiet)
    if why is not None:
        log(f"gesture: {cue} held, {why}")
        return {"result": f"held:{why}"}
    if not send({"command": "gesture", "name": cue}):        # the body helper runs only inside a Home session: at rest it says False
        log(f"gesture: {cue} held, no body")
        return {"result": "held:no body"}
    log(f"gesture: {cue} asked of the body ({payload.get('gesture')})")
    return {"result": "ran"}
