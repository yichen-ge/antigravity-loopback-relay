#!/usr/bin/python3
"""Expose this user's agy hub listeners on 127.0.0.1 without changing hosts."""

import asyncio
from contextlib import suppress
import os
from pathlib import Path
import re
import signal


AGY = str(Path.home() / ".gemini/bin/agy")


def hub_ports():
    """Find live hub sockets owned by this user's actual agy processes."""
    candidates = {}
    for process in Path("/proc").iterdir():
        if not process.name.isdigit():
            continue
        try:
            if process.stat().st_uid != os.getuid():
                continue
            args = (process / "cmdline").read_bytes().split(b"\0")
            if not args or os.fsdecode(args[0]) != AGY or b"--hub" not in args:
                continue
            ports = {
                int(arg.split(b"=", 1)[1])
                for arg in args
                if re.fullmatch(rb"--hub-port=\d+", arg)
            }
            inodes = set()
            for fd in (process / "fd").iterdir():
                with suppress(OSError):
                    link = fd.readlink().as_posix()
                    if link.startswith("socket:["):
                        inodes.add(link[8:-1])
            for port in ports:
                candidates.setdefault(port, set()).update(inodes)
        except (OSError, ValueError):
            continue

    targets = set()
    for row in Path("/proc/net/tcp").read_text().splitlines()[1:]:
        fields = row.split()
        address, port_hex = fields[1].split(":")
        port = int(port_hex, 16)
        if (
            fields[3] == "0A"
            and address == "0101007F"  # 127.0.1.1 in /proc/net/tcp
            and fields[9] in candidates.get(port, ())
        ):
            targets.add(port)
    return targets


async def pump(reader, writer):
    while data := await reader.read(65536):
        writer.write(data)
        await writer.drain()
    with suppress(OSError):
        writer.write_eof()


async def relay(reader, writer, port):
    upstream = None
    try:
        remote_reader, upstream = await asyncio.wait_for(
            asyncio.open_connection("127.0.1.1", port), timeout=5
        )
        tasks = [
            asyncio.create_task(pump(reader, upstream)),
            asyncio.create_task(pump(remote_reader, writer)),
        ]
        try:
            await asyncio.gather(*tasks)
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
    except (OSError, asyncio.TimeoutError):
        pass
    finally:
        for stream in (writer, upstream):
            if stream is not None:
                stream.close()


async def main():
    stopped = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stopped.set)
    servers = {}
    busy = set()
    try:
        while not stopped.is_set():
            targets = await asyncio.to_thread(hub_ports)
            busy.intersection_update(targets)
            for port in set(servers) - targets:
                server = servers.pop(port)
                server.close()
                await server.wait_closed()
                print(f"Stopped relay for port {port}", flush=True)
            for port in targets - servers.keys():
                try:
                    servers[port] = await asyncio.start_server(
                        lambda r, w, p=port: relay(r, w, p), "127.0.0.1", port
                    )
                    busy.discard(port)
                    print(f"127.0.0.1:{port} -> 127.0.1.1:{port}", flush=True)
                except OSError as error:
                    if port not in busy:
                        print(f"Cannot relay port {port}: {error}", flush=True)
                        busy.add(port)
            with suppress(asyncio.TimeoutError):
                await asyncio.wait_for(stopped.wait(), timeout=0.5)
    finally:
        for server in servers.values():
            server.close()
            await server.wait_closed()


if __name__ == "__main__":
    asyncio.run(main())
