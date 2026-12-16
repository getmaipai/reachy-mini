import json

from maipai_body.bodies.reachy_mini.voice_views import STOCK_VOICES, view


def test_stock_lists_nine_fixed_voices():
    result = view("stock", None, None)
    assert [v["name"] for v in result["voices"]] == STOCK_VOICES
    assert len(result["voices"]) == 9


def test_stock_has_no_downloads_and_is_read_only():
    result = view("stock", None, None)
    assert result["read_only"] is True
    assert result["downloads"] is False


def test_stock_marks_current_voice():
    result = view("stock", "Serena", None)
    assert result["selected"] == "Serena"
    marked = [v["name"] for v in result["voices"] if v.get("current")]
    assert marked == ["Serena"]


def test_stock_unknown_current_falls_back_to_default():
    result = view("stock", "NoSuchVoice", None)
    assert result["selected"] == "Aiden"
    assert result["fell_back"] is True
    assert "NoSuchVoice" in result["note"]


def test_stock_missing_current_uses_default_silently():
    result = view("stock", None, None)
    assert result["selected"] == "Aiden"
    assert result["fell_back"] is False


def test_mini_lists_mini_voices_with_current_marked():
    result = view("mini", "nova", ["sage", "marlow", "nova"])
    assert [v["name"] for v in result["voices"]] == ["sage", "marlow", "nova"]
    assert result["selected"] == "nova"
    marked = [v["name"] for v in result["voices"] if v.get("current")]
    assert marked == ["nova"]


def test_mini_allows_downloads():
    result = view("mini", None, ["sage", "marlow"])
    assert result["read_only"] is False
    assert result["downloads"] is True


def test_mini_unknown_current_falls_back_and_says_so():
    result = view("mini", "ghost", ["sage", "marlow"])
    assert result["selected"] == "sage"
    assert result["fell_back"] is True
    assert "ghost" in result["note"]


def test_none_mode_gives_empty_list_with_reason():
    result = view("none", "Aiden", None)
    assert result["voices"] == []
    assert result["selected"] is None
    assert "why" in result["note"].lower() or any(
        word in result["note"].lower()
        for word in ("because", "no ", "not ")
    )


def test_unknown_mode_gives_empty_list_with_next_step():
    result = view("weird-mode", None, None)
    assert result["voices"] == []
    assert result["selected"] is None
    assert len(result["note"]) > 0


def test_mini_without_any_voices_still_returns_a_note():
    result = view("mini", None, [])
    assert result["voices"] == []
    assert isinstance(result["note"], str) and result["note"]


def test_output_is_json_serializable():
    for mode, current, mini in [
        ("stock", "Eric", None),
        ("mini", "nova", ["sage", "nova"]),
        ("none", None, None),
        ("whatever", "x", None),
    ]:
        payload = json.dumps(view(mode, current, mini))
        assert isinstance(payload, str) and payload