"""Stand-in for the Reachy Eyes LED board library (hardware): the agent opens it and writes text commands to a serial line. Used only by the acceptance tests."""


class _Serial:
    write_timeout = 1.0

    def write(self, data):
        return len(data)


class _Device:
    _serial = _Serial()

    def get_status(self):
        return "REACHY_MINI_EYES ok"

    def close(self):
        pass


class _Eyes:
    _device = _Device()

    def __getattr__(self, name):
        return lambda *args, **kwargs: None


def create():
    return _Eyes()
