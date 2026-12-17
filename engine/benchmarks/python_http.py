"""Controlled loopback HTTP baseline; no production scanner policy is modified.
Same 128 requests, new client per request, 10 ms fixture delay, 2 byte body as Rust.
Not a full scanner benchmark: no DNS, TLS or findings, no resource isolation.
"""
import asyncio
import json
import time
import httpx

async def respond(reader, writer):
    try:
        await reader.readuntil(b'\r\n\r\n')
        await asyncio.sleep(.01)
        writer.write(b'HTTP/1.1 200 OK\r\nContent-Length: 2\r\nConnection: close\r\n\r\nok')
        await writer.drain()
    finally:
        writer.close()
        await writer.wait_closed()

async def main():
    server = await asyncio.start_server(respond, '127.0.0.1', 0)
    port = server.sockets[0].getsockname()[1]
    async with server:
        for concurrency in (1, 4, 16):
            queue = asyncio.Queue()
            for i in range(128):
                queue.put_nowait(i)
            times = []
            async def worker():
                while not queue.empty():
                    queue.get_nowait()
                    start = time.perf_counter()
                    async with httpx.AsyncClient(trust_env=False, follow_redirects=False, timeout=10) as client:
                        response = await client.get(f'http://127.0.0.1:{port}/', headers={'Host': 'fixture.example'})
                        assert response.status_code == 200 and response.content == b'ok'
                    times.append((time.perf_counter()-start)*1000)
            start = time.perf_counter()
            await asyncio.gather(*(worker() for _ in range(concurrency)))
            elapsed = (time.perf_counter()-start)*1000
            times.sort()
            assert len(times) == 128
            print(json.dumps(dict(benchmark='loopback_http_10ms', runtime='python_httpx', jobs=128,
                concurrency=concurrency, elapsed_ms=elapsed, p50_ms=times[63], p95_ms=times[121], p99_ms=times[126])))

if __name__ == '__main__':
    asyncio.run(main())
