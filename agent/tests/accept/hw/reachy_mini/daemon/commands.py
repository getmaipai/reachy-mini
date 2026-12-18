"""Daemon command stand-ins: accept any arguments and do nothing."""


class SetSpeechOffsetsCmd:
    def __init__(self, *args, **kwargs):
        self.args = args
        self.kwargs = kwargs


class SetWobblingCmd:
    def __init__(self, *args, **kwargs):
        self.args = args
        self.kwargs = kwargs
