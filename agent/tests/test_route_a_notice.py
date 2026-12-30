"""The first start of the interim front pulls its models from the network, so the nearby computer gets told before it happens."""
import pathlib
import re

SERVE = pathlib.Path(__file__).resolve().parents[1] / "route-a" / "serve.sh"


def front_block():
    """The part of the start branch that launches speech-to-speech, as one string."""
    text = SERVE.read_text()
    match = re.search(r'if ! alive "\$RUN/front\.pid"; then(.*?)\n\s*fi\n', text, re.S)
    assert match, "serve.sh has no front launch block in the start branch"
    return " ".join(match.group(0).split())


def test_plan_pv4_first_start_announces_online_download():
    block = front_block()
    guard = re.search(r'\[\s*-f\s*"\$BASE/warm"\s*\]\s*\|\|\s*(.*)', block)
    assert guard, f'the front launch does not notice the missing warm marker: {block}'
    notice = guard.group(1)
    assert 'echo "serve:' in notice, f'the missing warm marker prints nothing: {notice}'
    lowered = notice.lower()
    for word in ("first", "download"):
        assert word in lowered, f'the first-start notice should mention {word}: {notice}'


# The plan row names this test without the prefix; same check.
test_first_start_announces_online_download = test_plan_pv4_first_start_announces_online_download