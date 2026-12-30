"""The two ways one test has reached into another: a stand-in Home on a leased port, and a retry timer left running."""
import agent_service
from stand_ins import outside_lease


class Bound:
    def __init__(self, port):
        self.server_address, self.closed = ("127.0.0.1", port), False

    def server_close(self):
        self.closed = True


def test_a_stand_in_home_never_takes_a_leased_port():
    made = [Bound(62950), Bound(62999), Bound(50123)]
    ports = iter(made)
    assert outside_lease(lambda: next(ports)) is made[2]
    assert [b.closed for b in made] == [True, True, False]


_LEFT = []


def test_a_retry_scheduled_by_a_test_is_tracked(cancelled_retries):
    agent_service._later(60, lambda: None)
    assert len(cancelled_retries) == 1
    _LEFT.extend(cancelled_retries)


def test_the_retry_was_cancelled_when_its_test_ended():
    assert _LEFT and all(t.finished.is_set() for t in _LEFT)
