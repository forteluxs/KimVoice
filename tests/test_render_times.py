"""Keep offline preflight estimates in sync with the worker budget."""
import json
from pathlib import Path
import unittest

from backend.music.plan import Music
from backend.music.service import estimate_request

TABLE = Path(__file__).resolve().parents[1] / "frontend/post/render-times.json"


def budgets():
    result = {}
    for seconds in (5, 15, 30, 60):
        for cores in (2, 4):
            for mode in ("eco", "full"):
                music = Music(mode="instrumental", style="Pop", cores=cores,
                              seconds=max(15, seconds), preview=seconds == 5, eco=mode == "eco")
                result[f"{seconds}/{cores}/{mode}"] = estimate_request(music.request(0), cores)
    return result


class RenderTimes(unittest.TestCase):
    def test_offline_estimates(self):
        self.assertEqual(json.loads(TABLE.read_text()), budgets())


if __name__ == "__main__":
    unittest.main()
