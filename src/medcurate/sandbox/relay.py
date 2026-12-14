"""Byte relay between a TCP port and a unix socket: the sandbox's only network path, to the vLLM server.

The sandbox runs in its own network namespace with only loopback, so the sandbox side listens on 127.0.0.1 and
forwards to a unix socket bind-mounted from the host, where llm_proxy.py (started by the runner) or the
unix-to-tcp mode below forwards to the model server. Plain bytes, so streaming (SSE) responses pass through
unchanged. Python 3.9+, stdlib only; it runs under the sandbox's system python3 (/usr/bin), not the agent's env.

  sandbox side: relay.py tcp-to-unix PORT SOCKET_PATH
  host side:    relay.py unix-to-tcp SOCKET_PATH HOST:PORT
"""

import asyncio
import os
import sys


async def pipe(reader, writer):
    try:
        while True:
            data = await reader.read(65536)
            if not data:
                break
            writer.write(data)
            await writer.drain()
    except (ConnectionError, asyncio.CancelledError):
        pass
    finally:
        writer.close()


def handler(connect):
    async def handle(client_reader, client_writer):
        try:
            upstream_reader, upstream_writer = await connect()
        except OSError:
            client_writer.close()
            return
        await asyncio.gather(pipe(client_reader, upstream_writer), pipe(upstream_reader, client_writer))
    return handle


async def main(mode, a, b):
    if mode == "unix-to-tcp":
        host, port = b.rsplit(":", 1)
        if os.path.exists(a):
            os.unlink(a)
        server = await asyncio.start_unix_server(
            handler(lambda: asyncio.open_connection(host, int(port))), path=a)
    elif mode == "tcp-to-unix":
        server = await asyncio.start_server(
            handler(lambda: asyncio.open_unix_connection(b)), "127.0.0.1", int(a))
    else:
        sys.exit(f"unknown mode {mode!r}; use unix-to-tcp or tcp-to-unix")
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    asyncio.run(main(*sys.argv[1:]))
