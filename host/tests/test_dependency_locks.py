# ruff: noqa: E501
"""The remaining dependency locks (lane locks): a control that needs something else shows the gray lock row with its message and fix button, never a hidden field, a banner or a dead control.

One test pair per row of the dependency table in docs/design/dashboard-wizards.md: with the need unmet the lock shows with the right message and fix text and no live control; with the need
met the live control shows and no lock. The fix buttons are checked by what they do (open the how-to sheet, go to the page that fixes it, read the robot again). The robot rows run on a
one-robot host and on a two-robot host where only one robot is offline. Real Chrome against the settings stand-in; the tests skip when this machine has no Chrome. Placement: host tests."""

from __future__ import annotations


# The messages and fix labels of the new needs: DEPS name -> (message, fix label).
NEW_DEPS = {
    "wakepkg": ("Needs the wake word package switched on.", "How to turn it on"),
    "wakemodel": ("Needs a trained wake model.", "Make a wake word"),
    "interppkg": ("Needs the interpreter package switched on.", "How to turn it on"),
    "coachpkg": ("Needs the language coach package switched on.", "How to turn it on"),
    "wifi": ("Needs Wi-Fi joined on the robot.", "Try again"),
    "timesrc": ("Needs a firmware update with a time source.", "Update firmware"),
    "brain": ("Needs an AI chosen.", "Choose your AI"),
    "adopted": ("Needs the robot adopted. Plug it in with the USB cable.", "Show me how"),
}
ONLINE = ("Needs the robot online.", "Try again")


# ---- the table in code, the words, and the document ------------------------------------------------------


def test_the_adopted_message_is_short_and_plain() -> None:
    message = NEW_DEPS["adopted"][0]
    assert len(message.split()) < 30 and chr(0x2014) not in message


