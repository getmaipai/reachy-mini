"""Rediscovery: parsing, lost, found, repoint, neighbors ignored, no repeats."""
import discovery


class Clock:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


def ann(ip="192.0.2.20", port=8787, inst="a"):
    return discovery.parse_announcement(discovery.make_announcement(ip, port, inst))


def test_parse_good():
    assert ann() == discovery.Announcement("192.0.2.20", 8787, "a")


def test_parse_bad_inputs():
    for bad in (b"", b"HELLO 1.2.3.4 80 a", b"MAIPAI-BRAIN/2 192.0.2.1 80 a", b"MAIPAI-BRAIN/1 notip 80 a",
                b"MAIPAI-BRAIN/1 192.0.2.1 70000 a", b"MAIPAI-BRAIN/1 192.0.2.1 0 a", b"\xff\xfe", b"MAIPAI-BRAIN/1 192.0.2.1 80"):
        assert discovery.parse_announcement(bad) is None


def test_lost_once_then_found_on_new_address():
    c = Clock()
    r = discovery.Rediscovery(now=c)
    r.on_announcement(ann())
    assert r.tick() == []
    c.t += 31
    assert r.tick() == [("lost",)]
    assert r.tick() == []
    r.on_announcement(ann(ip="192.0.2.99"))
    assert r.tick() == [("found", "192.0.2.99", 8787)]
    assert r.tick() == []


def test_repoint_while_healthy_fires_once():
    c = Clock()
    r = discovery.Rediscovery(now=c)
    r.on_announcement(ann())
    c.t += 10
    r.on_announcement(ann(ip="192.0.2.50"))
    r.on_announcement(ann(ip="192.0.2.50"))
    assert r.tick() == [("repoint", "192.0.2.50", 8787)]
    assert r.tick() == []


def test_neighbor_with_other_instance_is_ignored():
    c = Clock()
    r = discovery.Rediscovery(now=c)
    r.pair("mine")
    r.on_announcement(ann(inst="mine"))
    r.on_announcement(ann(ip="192.0.2.77", inst="theirs"))
    assert r.tick() == []
    assert r.address == ("192.0.2.20", 8787)


def test_heard_announcements_keep_it_alive():
    c = Clock()
    r = discovery.Rediscovery(now=c)
    r.on_announcement(ann())
    for _ in range(10):
        c.t += 10
        r.on_announcement(ann())
        assert r.tick() == []


def test_listen_once_uses_fake_socket():
    class Sock:
        def recvfrom(self, n):
            return discovery.make_announcement("192.0.2.5", 1, "x"), ("192.0.2.5", 1)

    r = discovery.Rediscovery(now=Clock())
    assert discovery.listen_once(Sock(), r) is True
    assert r.address == ("192.0.2.5", 1)
