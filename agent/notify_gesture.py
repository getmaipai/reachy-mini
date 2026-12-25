"""Home's wordless gesture command (notify_gesture), the robot half: which cue the body runs, and the reasons it holds still.

Home names a gesture ("arrival": a face it cannot name or someone seen a while ago; "perk": something worth a glance). The body runs
a short cue for it. A sleeping, handled, fallen or quiet-hours robot holds still. One log line per gesture.

TODO(commons): the name map and the hold rule are bot-neutral and belong in bot-host behind the `motion` capability, so StackChan
shares them; only the cue the body runs stays here."""
CUES = {"arrival": "nod", "nod": "nod", "perk": "perk"}       # Home's gesture name -> the body's cue name


def handle(payload, send, asleep, handled, faulted, quiet, log):
    """Answer a notify_gesture: {"result": "ran"} when the body was asked, else {"result": "held:<why>"}. Never raises."""
    name = payload.get("gesture") if isinstance(payload, dict) else None
    cue = CUES.get(name) if isinstance(name, str) else None
    why = ("unknown gesture" if cue is None else "no body" if send is None else "asleep" if asleep else "being handled" if handled
           else "stuck or fallen" if faulted else "quiet hours" if quiet else None)
    shown = cue or (name if isinstance(name, str) else "?")
    if why is not None:
        log(f"gesture: {shown} held, {why}")
        return {"result": f"held:{why}"}
    send({"command": "gesture", "name": cue})
    log(f"gesture: {cue} asked of the body ({name})")
    return {"result": "ran"}
