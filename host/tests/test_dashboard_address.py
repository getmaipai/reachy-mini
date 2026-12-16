"""The robot's ``.local`` name also gives an IPv6 link-local address that never answers, so the SDK client is given the IPv4 address."""

from __future__ import annotations

import socket

from maipai_body import reachy_dashboard as dash


def test_the_ipv4_address_is_used_when_the_name_has_one(monkeypatch):
    def lookup(host, port, family=0, type=0, *args, **kwargs):
        assert family == socket.AF_INET
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("192.0.2.7", port))]

    monkeypatch.setattr(socket, "getaddrinfo", lookup)
    assert dash._ipv4_address("reachy-mini.local", 8000) == "192.0.2.7"


def test_the_name_is_kept_when_it_cannot_be_looked_up(monkeypatch):
    def lookup(*args, **kwargs):
        raise socket.gaierror("no such name")

    monkeypatch.setattr(socket, "getaddrinfo", lookup)
    assert dash._ipv4_address("reachy-mini.local", 8000) == "reachy-mini.local"
