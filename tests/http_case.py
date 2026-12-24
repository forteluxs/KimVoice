import asyncio
import unittest


class LocalAPI(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        # Keep thread callbacks responsive when the sandbox blocks socketpair.
        loop = asyncio.get_running_loop()
        def beat():
            self.timer = loop.call_later(.03,beat)
        beat()
        self.addCleanup(lambda:self.timer.cancel())
