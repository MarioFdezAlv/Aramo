"""Synthetic comparison only; this does NOT benchmark the production scanner."""
import asyncio
import json
import time

async def benchmark(concurrency):
    queue = asyncio.Queue()
    for job in range(128):
        queue.put_nowait(job)
    results = []
    async def worker():
        while not queue.empty():
            job = queue.get_nowait()
            await asyncio.wait_for(asyncio.sleep(0.01), timeout=1)
            results.append(job)
    start = time.perf_counter()
    await asyncio.gather(*(worker() for _ in range(concurrency)))
    assert len(set(results)) == 128
    print(json.dumps(dict(schema_version=1, benchmark='synthetic_sleep_not_network',
                         runtime='python_asyncio', jobs=128, concurrency=concurrency,
                         elapsed_ms=(time.perf_counter()-start)*1000)))

async def main():
    for concurrency in (1, 4, 16, 32):
        await benchmark(concurrency)

if __name__ == '__main__':
    asyncio.run(main())
