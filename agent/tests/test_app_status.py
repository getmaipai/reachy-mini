"""app_status talks to a websocket JSON-RPC server using only the standard library (checked against the websockets package)."""
import asyncio
import json
import threading

import app_status


def serve(result, ready, box):
    import websockets

    async def handler(ws):
        msg = json.loads(await ws.recv())
        await ws.send(json.dumps({"jsonrpc": "2.0", "id": msg["id"], "result": result}))

    async def main():
        async with websockets.serve(handler, "127.0.0.1", 0) as srv:
            box["port"] = srv.sockets[0].getsockname()[1]
            ready.set()
            await asyncio.sleep(3)

    asyncio.run(main())


def test_reads_backend_connected_from_a_real_websocket_server():
    for value in (True, False):
        ready, box = threading.Event(), {}
        threading.Thread(target=serve, args=({"backend_connected": value, "pad": "x" * 300}, ready, box), daemon=True).start()
        assert ready.wait(5)
        assert app_status.call("conversation.status", port=box["port"])["backend_connected"] is value


def test_no_server_means_none():
    assert app_status.call("conversation.status", port=1, timeout=0.5) is None
