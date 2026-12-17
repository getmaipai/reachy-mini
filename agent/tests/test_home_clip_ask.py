"""Home asks for a few seconds of what the robot hears; nothing is recorded otherwise."""
import home_client

BLOCK = b"\x01\x00" * home_client.FRAMES


def capture():
    sent = []
    return home_client.ClipCapture(lambda request_id, pcm: sent.append((request_id, pcm))), sent


def test_nothing_is_kept_until_home_asks():
    clip, sent = capture()
    for _ in range(100):
        clip.block(BLOCK)
    assert clip.blocks == [] and sent == []


def test_an_asked_clip_is_sent_once_at_the_asked_length():
    clip, sent = capture()
    assert clip.ask({"request_id": "abc123", "seconds": 1})
    for _ in range(80):
        clip.block(BLOCK)
    assert [(request_id, len(pcm)) for request_id, pcm in sent] == [("abc123", home_client.RATE * 2)]
    assert clip.blocks == []


def test_length_count_and_request_id_are_bounded():
    clip, sent = capture()
    assert not clip.ask({"request_id": "../x", "seconds": 1})
    assert clip.ask({"request_id": "a1", "seconds": 600})
    assert not clip.ask({"request_id": "a2", "seconds": 1})
    for _ in range(1000):
        clip.block(BLOCK)
    assert len(sent[0][1]) == home_client.RATE * 2 * home_client.CLIP_MAX_S
    for n in range(10):
        if clip.ask({"request_id": f"b{n}", "seconds": 1}):
            for _ in range(60):
                clip.block(BLOCK)
    assert len(sent) == home_client.CLIPS_PER_SESSION


def test_the_end_of_a_conversation_drops_a_half_taken_clip():
    clip, sent = capture()
    clip.ask({"request_id": "a1", "seconds": 8})
    clip.block(BLOCK)
    clip.reset()
    for _ in range(500):
        clip.block(BLOCK)
    assert sent == [] and clip.blocks == []
