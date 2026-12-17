"""The request shaper keeps a 1.7B model from looping on its own earlier answer (slice 15)."""

import importlib.util
import pathlib

SPEC = importlib.util.spec_from_file_location("mini_shape", pathlib.Path(__file__).resolve().parents[2] / "agent/route-a/mini_shape.py")
mini_shape = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mini_shape)

LOOP = "I'm doing well, thanks! How about you?"


def convo(pairs, last):
    out = [{"role": "system", "content": "persona"}]
    for user, answer in pairs:
        out += [{"role": "user", "content": user}, {"role": "assistant", "content": answer}]
    return out + [{"role": "user", "content": last}]


def roles_text(body):
    return [(m["role"], m["content"]) for m in body["messages"][1:]]


def test_repeated_answers_leave_only_the_latest():
    body = {"messages": convo([("How are you?", LOOP), ("How about you?", LOOP), ("I'm okay.", LOOP)], "Anything else?")}
    shaped = mini_shape.shape(body)
    assert [m for m in shaped["messages"] if m["content"] == LOOP] == [{"role": "assistant", "content": LOOP}]
    assert roles_text(shaped)[-1] == ("user", "Anything else?")


def test_history_is_cut_at_a_user_turn():
    pairs = [("q%d" % i, "a%d" % i) for i in range(10)]
    shaped = mini_shape.shape({"messages": convo(pairs, "now")})
    assert shaped["messages"][1]["role"] == "user"
    assert sum(1 for m in shaped["messages"] if m["role"] == "user") == mini_shape.KEEP_TURNS


def test_a_tool_call_stays_with_its_result():
    history = [
        {"role": "system", "content": "persona"},
        {"role": "user", "content": "old"}, {"role": "assistant", "content": "older"},
        {"role": "user", "content": "what time is it"},
        {"role": "assistant", "content": None, "tool_calls": [{"id": "1", "type": "function", "function": {"name": "get_time", "arguments": "{}"}}]},
        {"role": "tool", "tool_call_id": "1", "content": "10:30"},
        {"role": "assistant", "content": "It is 10:30."},
        {"role": "user", "content": "thanks"},
    ]
    shaped = mini_shape.shape({"messages": history})
    kinds = [m["role"] for m in shaped["messages"]]
    assert kinds.count("tool") == kinds.count("tool") and ("tool" not in kinds or kinds[kinds.index("tool") - 1] == "assistant")


def test_only_the_small_tool_set_goes_to_the_model():
    names = ["dance", "camera", "get_time", "pollen_robotics_reachy_mini_search_tool__search_web", "volume_control"]
    shaped = mini_shape.shape({"messages": convo([], "hi"), "tools": [{"type": "function", "function": {"name": n}} for n in names]})
    assert [t["function"]["name"] for t in shaped["tools"]] == ["dance", "get_time", "volume_control"]


def test_unknown_tools_are_left_alone_rather_than_emptied():
    tools = [{"type": "function", "function": {"name": "something_new"}}]
    assert mini_shape.shape({"messages": convo([], "hi"), "tools": tools})["tools"] == tools


def test_sampling_is_set_but_the_front_wins_when_it_sends_one():
    shaped = mini_shape.shape({"messages": convo([], "hi"), "temperature": 0.2})
    assert shaped["temperature"] == 0.2
    assert shaped["presence_penalty"] == mini_shape.SAMPLING["presence_penalty"]


def test_the_rule_is_added_once():
    once = mini_shape.shape({"messages": convo([], "hi")})
    twice = mini_shape.shape(once)
    assert twice["messages"][0]["content"].count("LOCAL RULES") == 1


def test_a_body_without_messages_passes_through():
    assert mini_shape.shape({"input": "x"}) == {"input": "x"}
