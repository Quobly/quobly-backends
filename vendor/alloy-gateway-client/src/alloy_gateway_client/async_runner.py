import asyncio
from collections.abc import Coroutine
from concurrent.futures import Future
from threading import Thread
from typing import Any


class AsyncRunner:
    def __init__(self):
        self._loop = asyncio.new_event_loop()

        self._thread = Thread(
            target=self._loop.run_forever,
            daemon=True,
        )
        self._thread.start()

    def run(self, coroutine: Coroutine[Any, Any, Any]) -> Any:
        future: Future = asyncio.run_coroutine_threadsafe(
            coroutine,
            self._loop,
        )
        return future.result()

    def close(self):
        self._loop.call_soon_threadsafe(self._loop.stop)
        self._thread.join()
        self._loop.close()
