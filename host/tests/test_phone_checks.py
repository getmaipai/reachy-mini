"""Slice 5: phone call checks over fake event lists from a FaceTime run."""

from maipai_body.bodies.reachy_mini.phone_checks import (
    check_ambiguity_holds_gaze_and_stays_quiet,
    check_indirect_remark_answers_phone_participant,
    check_phone_person_talking_elsewhere_gets_no_reply,
    check_screen_faces_eligible_tv_audio_excluded,
    check_speaker_following,
)


def _events(*rows):
    return sorted(rows, key=lambda e: e["t"])


def _call(t=0.0, participant="phone_face"):
    return {"t": t, "type": "call_start", "participant": participant}


def _speech(t, source, **kwargs):
    row = {"t": t, "type": "speech_onset", "source": source}
    row.update(kwargs)
    return row


def _gaze(t, target, **kwargs):
    row = {"t": t, "type": "gaze", "target": target}
    row.update(kwargs)
    return row


def _reply(t, target, **kwargs):
    row = {"t": t, "type": "reply", "target": target}
    row.update(kwargs)
    return row


def test_speaker_following_passes():
    events = _events(
        _call(),
        _speech(1.0, "owner"),
        _gaze(1.2, "owner_track"),
        _speech(4.0, "phone_face"),
        _gaze(4.2, "phone_face_track"),
    )
    assert check_speaker_following(events) == "pass"


def test_speaker_following_reports_wrong_target():
    events = _events(
        _call(),
        _speech(1.0, "owner"),
        _gaze(1.2, "phone_face_track"),
    )
    reason = check_speaker_following(events)
    assert reason.startswith("gaze at ") and "owner_track" in reason


def test_speaker_following_reports_missing_gaze():
    events = _events(_call(), _speech(1.0, "owner"))
    reason = check_speaker_following(events)
    assert "no gaze move after speech onset at " in reason


def test_speaker_following_without_call_reports_reason():
    events = [_speech(1.0, "owner"), _gaze(1.2, "owner_track")]
    assert check_speaker_following(events).startswith("no call start in playback")


def test_indirect_remark_answers_phone_participant():
    events = _events(
        _call(),
        _speech(2.0, "phone_face"),
        {
            "t": 3.0,
            "type": "remark",
            "text_key": "mom_thinks_you_are_cute",
            "speaker": "phone_face",
        },
        _reply(3.5, "phone_face"),
    )
    assert check_indirect_remark_answers_phone_participant(events) == "pass"


def test_indirect_remark_answers_established_participant_not_owner():
    events = _events(
        _call(participant="phone_face"),
        _speech(2.0, "phone_face"),
        {"t": 3.0, "type": "remark", "text_key": "mom_thinks_you_are_cute"},
        _reply(3.5, "owner_track"),
    )
    reason = check_indirect_remark_answers_phone_participant(events)
    assert reason.startswith("reply at ") and "phone_face" in reason


def test_indirect_remark_without_reply_reports_reason():
    events = _events(_call(), _speech(2.0, "phone_face"), {"t": 3.0, "type": "remark"})
    reason = check_indirect_remark_answers_phone_participant(events)
    assert "no reply after remark at " in reason


def test_indirect_remark_without_call_reports_reason():
    events = [{"t": 3.0, "type": "remark", "text_key": "mom_thinks_you_are_cute"}]
    reason = check_indirect_remark_answers_phone_participant(events)
    assert reason.startswith("no call start in playback")


def test_phone_person_talking_elsewhere_gets_no_reply():
    events = _events(
        _call(),
        _speech(2.0, "phone_face", addressed_to="roommate"),
        _reply(2.6, "phone_face"),
    )
    reason = check_phone_person_talking_elsewhere_gets_no_reply(events)
    assert reason.startswith("reply at ") and "addressed to roommate" in reason


def test_phone_person_talking_elsewhere_with_no_reply_passes():
    events = _events(
        _call(),
        _speech(2.0, "phone_face", addressed_to="roommate"),
        {"t": 2.4, "type": "gaze_hold", "held": True},
    )
    assert check_phone_person_talking_elsewhere_gets_no_reply(events) == "pass"


def test_phone_person_talking_elsewhere_without_call_reports_reason():
    events = [_speech(2.0, "phone_face", addressed_to="roommate")]
    reason = check_phone_person_talking_elsewhere_gets_no_reply(events)
    assert reason.startswith("no call start in playback")


def test_ambiguity_holds_gaze_and_stays_quiet():
    events = _events(
        _call(),
        _speech(2.0, "owner_or_phone_face", ambiguous=True),
        {"t": 2.2, "type": "gaze_hold", "held": True},
    )
    assert check_ambiguity_holds_gaze_and_stays_quiet(events) == "pass"


def test_ambiguity_without_hold_reports_reason():
    events = _events(_call(), _speech(2.0, "owner_or_phone_face", ambiguous=True))
    reason = check_ambiguity_holds_gaze_and_stays_quiet(events)
    assert reason.startswith("ambiguous speech at ") and "gaze hold" in reason


def test_ambiguity_with_reply_reports_reason():
    events = _events(
        _call(),
        _speech(2.0, "owner_or_phone_face", ambiguous=True),
        {"t": 2.2, "type": "gaze_hold", "held": True},
        _reply(2.5, "owner_track"),
    )
    reason = check_ambiguity_holds_gaze_and_stays_quiet(events)
    assert reason.startswith("reply at ") and "quiet" in reason


def test_ambiguity_without_events_reports_reason():
    events = [_call()]
    reason = check_ambiguity_holds_gaze_and_stays_quiet(events)
    assert reason.startswith("no ambiguous speech in playback")


def test_screen_faces_eligible_and_tv_audio_excluded():
    events = _events(
        _call(),
        {"t": 1.0, "type": "face", "region": "screen", "eligible_for_gaze": True},
        {"t": 2.0, "type": "audio_source", "cls": "tv", "excluded_from_replies": True},
        _speech(3.0, "phone_face"),
        _gaze(3.2, "screen_face_track"),
    )
    assert check_screen_faces_eligible_tv_audio_excluded(events) == "pass"


def test_screen_face_not_eligible_reports_reason():
    events = _events(
        _call(),
        {"t": 1.0, "type": "face", "region": "screen", "eligible_for_gaze": False},
    )
    reason = check_screen_faces_eligible_tv_audio_excluded(events)
    assert reason.startswith("screen face at ") and "eligible for gaze" in reason


def test_tv_audio_not_excluded_reports_reason():
    events = _events(
        _call(),
        {"t": 2.0, "type": "audio_source", "cls": "tv", "excluded_from_replies": False},
    )
    reason = check_screen_faces_eligible_tv_audio_excluded(events)
    assert reason.startswith("tv audio at ") and "excluded from replies" in reason


def test_check_reports_when_playback_lacks_call_and_evidence():
    events = []
    assert check_screen_faces_eligible_tv_audio_excluded(events).startswith(
        "no screen face or tv audio evidence"
    )