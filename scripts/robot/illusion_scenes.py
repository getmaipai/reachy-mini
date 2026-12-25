"""The ten watched scenes for the illusion of a person in the room. Bot-neutral: no log patterns here.

Intent: one list a person can act out in front of any MaiPai robot, with the behaviors each scene should show.
Placement: written here first; it moves to commons bot-host (a scene list plus the fired or not-fired record) so StackChan
runs the same scenes. The Reachy log patterns stay in illusion_check.py.
Each scene is one sentence the owner does with no tools. Each expected behavior has an id the checker looks up.
"""

SCENES = [
    {"id": 1, "title": "Walk in and smile",
     "do": "Be out of the room for ten minutes, walk into view, stop in front of the robot and smile at it.",
     "expect": [("turns_to_person", "turns to face you"),
                ("greets", "greets you, with a wave or a hello"),
                ("smiles_back", "smiles back")]},
    {"id": 2, "title": "Clap off to one side",
     "do": "Stand to one side of the robot, out of its view, and clap once or laugh out loud.",
     "expect": [("sound_glance", "turns its head toward the sound and back")]},
    {"id": 3, "title": "Look at something",
     "do": "Stand in front of the robot and look at an object off to one side for three seconds.",
     "expect": [("shared_look", "glances at the same object")]},
    {"id": 4, "title": "Its name, to it and about it",
     "do": "Say its name in a sentence to the robot, wait for the answer, then say its name to someone else as if the robot was not there.",
     "expect": [("name_answers", "answers when the name is said to it"),
                ("name_ignores", "stays quiet when the name is only mentioned")]},
    {"id": 5, "title": "Cut in",
     "do": "Ask it a question and, while it answers, talk over it with a correction.",
     "expect": [("cut_in_stops", "stops talking when you cut in"),
                ("cut_in_picks_up", "answers the correction")]},
    {"id": 6, "title": "A long pause",
     "do": "Start a sentence to it, stop for five seconds in the middle, then finish.",
     "expect": [("waits_in_pause", "waits and does not jump in")]},
    {"id": 7, "title": "Tease it",
     "do": "Tease the robot, then ask it, \"Are you a robot?\"",
     "expect": [("tease_answers", "answers"),
                ("tease_in_character", "stays in character and tells the truth")]},
    {"id": 8, "title": "Two people talking",
     "do": "Stand near the robot with a second person and talk to each other for a minute without looking at it.",
     "expect": [("stays_quiet", "stays quiet")]},
    {"id": 9, "title": "Leave it alone",
     "do": "Leave the room and the robot alone for two minutes.",
     "expect": [("idle_life", "moves a little on its own"),
                ("not_frozen", "does not freeze or restart")]},
    {"id": 10, "title": "Home is off",
     "do": "With MaiPai Home switched off, say its wake word and ask it something.",
     "expect": [("says_away", "tells you Home is away"),
                ("local_commands", "still does the local commands, such as the time"),
                ("reconnects", "keeps trying and comes back when Home returns")]},
]


def behavior_ids():
    """Every behavior id in scene order."""
    return [bid for scene in SCENES for bid, _ in scene["expect"]]
