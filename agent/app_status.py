"""Ask Pollen's conversation app (JSON-RPC over a websocket on port 7860) whether its brain is connected, with the standard library only.

The kit's venv has no websocket package, and one small request does not need one. Returns True or False, or None when the app does not answer.
"""
import base64
import json
import os
import socket


def _read_exact(sock, n):
    data = b""
    while len(data) < n:
        chunk = sock.recv(n - len(data))
        if not chunk:
            raise ConnectionError("closed")
        data += chunk
    return data


def _read_frame(sock):
    head = _read_exact(sock, 2)
    length = head[1] & 0x7F
    if length == 126:
        length = int.from_bytes(_read_exact(sock, 2), "big")
    elif length == 127:
        length = int.from_bytes(_read_exact(sock, 8), "big")
    payload = _read_exact(sock, length)
    return head[0] & 0x0F, payload


def _send_text(sock, text):
    data = text.encode()
    mask = os.urandom(4)
    n = len(data)
    head = bytes([0x81]) + (bytes([0x80 | n]) if n < 126 else bytes([0x80 | 126]) + n.to_bytes(2, "big"))
    sock.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))


def call(method, params=None, host="127.0.0.1", port=7860, timeout=3.0):
    """One JSON-RPC call; the result dict, or None when the app does not answer."""
    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            sock.settimeout(timeout)
            key = base64.b64encode(os.urandom(16)).decode()
            sock.sendall((f"GET /rpc HTTP/1.1\r\nHost: {host}:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                          f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
            reply = b""
            while b"\r\n\r\n" not in reply:
                chunk = sock.recv(1024)
                if not chunk:
                    return None
                reply += chunk
            if b" 101 " not in reply.split(b"\r\n", 1)[0]:
                return None
            _send_text(sock, json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}))
            for _ in range(10):
                opcode, payload = _read_frame(sock)
                if opcode != 1:
                    continue
                frame = json.loads(payload)
                if frame.get("id") == 1:
                    return None if frame.get("error") else (frame.get("result") or {})
    except (OSError, ValueError):
        return None
    return None


def backend_connected():
    """True or False for a local brain (the app points at the front on this robot's loopback); None for the hosted service or no answer.

    Only the local brain is watched: a Stock brain is Pollen's own service and its outages are Pollen's to word.
    """
    result = call("conversation.status")
    if result is None or str(result.get("hf_connection_mode") or "").lower() != "local":
        return None
    return bool(result.get("backend_connected"))
