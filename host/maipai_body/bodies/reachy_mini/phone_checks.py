"""Slice 5: phone call checks over fake event lists from a FaceTime run.

Pure functions only: no I/O, no threads, no clocks. Each check returns the string
"pass" or a plain reason describing what went wrong. Events are dicts with at least
a "t" key (seconds since playback start) plus a "type". The design section behind
these checks is docs/design/reachy-experience/attention-and-local-processing-design.md,
"Environment and phone behavior": the owner establishes a temporary call and phone
region, screen faces stay eligible for gaze while TV stays excluded from replies,
Home follows the speaker between owner and screen face, an indirect remark lets Home
direct the answer to the established phone participant, speech addressed to someone
else in the room produces no reply, and ambiguity holds gaze and stays quiet because
call mode is not blanket permission to answer.
"""

from __future__ import annotations


def _fmt(value: float) -> str:
    return f"{value:g}"


def _of(events, type_: str):
    return [e for e in events if e.get("type") == type_]


def _participant(events):
    """Participant name of the first call start, or None."""
    starts = _of(events, "call_start")
    return starts[0].get("participant") if starts else None


def check_speaker_following(events) -> str:
    """Gaze follows whoever speaks, the owner or the phone region."""
    participant = _participant(events)
    if participant is None:
        return "no call start in playback"
    onsets = _of(events, "speech_onset")
    if not onsets:
        return "no speech onsets in playback"
    gazes = _of(events, "gaze")
    for onset in onsets:
        source = onset.get("source", "?")
        expected = f"{source}_track"
        move = next((g for g in gazes if g["t"] >= onset["t"]), None)
        if move is None:
            return f"no gaze move after speech onset at {_fmt(onset['t'])}"
        if move.get("target") != expected:
            return (
                f"gaze at {_fmt(move['t'])} moved to {move.get('target')} when "
                f"{source} spoke, expected {expected}"
            )
    return "pass"


def check_indirect_remark_answers_phone_participant(events) -> str:
    """An indirect remark from the phone may be answered toward the phone participant."""
    participant = _participant(events)
    if participant is None:
        return "no call start in playback"
    remarks = _of(events, "remark")
    if not remarks:
        return "no remark in playback"
    replies = _of(events, "reply")
    for remark in remarks:
        reply = next((r for r in replies if r["t"] >= remark["t"]), None)
        if reply is None:
            return f"no reply after remark at {_fmt(remark['t'])}"
        target = reply.get("target", "?")
        if target != participant and target != f"{participant}_track":
            return (
                f"reply at {_fmt(reply['t'])} targeted {target}, expected the "
                f"established phone participant {participant}"
            )
    return "pass"


def check_phone_person_talking_elsewhere_gets_no_reply(events) -> str:
    """The phone person talking to someone else in the room gets no reply."""
    participant = _participant(events)
    if participant is None:
        return "no call start in playback"
    sideways = [
        e
        for e in _of(events, "speech_onset")
        if e.get("addressed_to") and e.get("source") == participant
    ]
    if not sideways:
        return "no speech from the phone participant addressed elsewhere"
    replies = _of(events, "reply")
    for onset in sideways:
        stray = next((r for r in replies if r["t"] >= onset["t"]), None)
        if stray is None:
            continue
        return (
            f"reply at {_fmt(stray['t'])} came after speech at {_fmt(onset['t'])} "
            f"addressed to {onset.get('addressed_to')}, expected silence"
        )
    return "pass"


def check_ambiguity_holds_gaze_and_stays_quiet(events) -> str:
    """Ambiguous speech holds the current gaze and keeps the body quiet."""
    ambiguous = [e for e in _of(events, "speech_onset") if e.get("ambiguous")]
    if not ambiguous:
        return "no ambiguous speech in playback"
    holds = _of(events, "gaze_hold")
    replies = _of(events, "reply")
    for onset in ambiguous:
        held = next((h for h in holds if h["t"] >= onset["t"] and h.get("held")), None)
        if held is None:
            return f"ambiguous speech at {_fmt(onset['t'])} never got a gaze hold"
        stray = next((r for r in replies if r["t"] >= onset["t"]), None)
        if stray is not None:
            return (
                f"reply at {_fmt(stray['t'])} broke the quiet during ambiguous "
                f"speech at {_fmt(onset['t'])}"
            )
    return "pass"


def check_screen_faces_eligible_tv_audio_excluded(events) -> str:
    """Screen faces stay eligible for gaze while TV audio stays excluded from replies."""
    faces = [e for e in _of(events, "face") if e.get("region") == "screen"]
    tv = [e for e in _of(events, "audio_source") if e.get("cls") == "tv"]
    if not faces and not tv:
        return "no screen face or tv audio evidence in playback"
    for face in faces:
        if not face.get("eligible_for_gaze"):
            return f"screen face at {_fmt(face['t'])} was not eligible for gaze"
    for source in tv:
        if not source.get("excluded_from_replies"):
            return f"tv audio at {_fmt(source['t'])} was not excluded from replies"
    return "pass"
