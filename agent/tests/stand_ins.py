"""A stand-in Home must not sit on a port the robot reads as leased.

The robot treats a Home address whose port is in the leased range (62900 to 62999) as a port lease, and asks it for the
other ports. A test server on port 0 lands there now and then, refuses that question, and the voice session closes.
"""
from maipai_bot_host.link import role_ports


def outside_lease(make):
    """Call `make()` (a bound server) until its port is outside the leased range, then close the rejected ones."""
    rejected = []
    while True:
        server = make()
        if not role_ports.PORT_MIN <= server.server_address[1] <= role_ports.PORT_MAX:
            break
        rejected.append(server)     # held until now, so the same port is not handed out again
    for other in rejected:
        other.server_close()
    return server
