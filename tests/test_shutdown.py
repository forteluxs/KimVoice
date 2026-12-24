import http.client
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest


class Shutdown(unittest.TestCase):
    def test_sigint_with_open_event_stream(self):
        with tempfile.TemporaryDirectory() as root, socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
            sock.close()
            # The event stream only resolves the checkpoint, it never loads weights.
            cache = Path(root)/"hub/models--k2-fsa--OmniVoice"
            (cache/"refs").mkdir(parents=True)
            (cache/"refs/main").write_text("test")
            snapshot = cache/"snapshots/test"
            snapshot.mkdir(parents=True)
            (snapshot/"model.safetensors").touch()
            env = dict(os.environ, KIMVOICE_PORT=str(port), KIMVOICE_DATA=root, KIMVOICE_MODELS=root)
            process = subprocess.Popen([sys.executable, "-m", "backend.main"], env=env,
                                       stderr=subprocess.PIPE, text=True, start_new_session=True)
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=4)
            try:
                for _ in range(100):
                    if process.poll() is not None:
                        self.fail(process.stderr.read())
                    try:
                        conn.connect()
                        break
                    except ConnectionRefusedError:
                        time.sleep(.05)
                conn.request("GET", "/voice/api/events")
                response = conn.getresponse()
                self.assertTrue(response.readline().startswith(b"data:"))
                process.send_signal(signal.SIGINT)
                _, log = process.communicate(timeout=4)
                self.assertIn("Application shutdown complete", log)
                self.assertNotIn("ERROR", log)
                self.assertEqual(response.read().strip(), b"")
            finally:
                conn.close()
                if process.poll() is None:
                    process.kill()
                    process.communicate()
