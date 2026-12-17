"""Robot audio over ssh: two long-lived subprocesses, a paced writer and one lock."""
import struct
import subprocess
import unittest

import numpy as np


class FakeStream:
    def __init__(self, data=b''):
        self.data = data
        self.written = b''
        self.closed = False

    def read(self, size=-1):
        chunk, self.data = (self.data[:size], self.data[size:]) if size > 0 else (self.data, b'')
        return chunk

    def write(self, payload):
        self.written += payload
        return len(payload)

    def close(self):
        self.closed = True


class FakeProcess:
    def __init__(self, argv, stdout=b'', code=None):
        self.argv = argv
        self.stdout = FakeStream(stdout) if 'arecord' in argv else None
        self.stdin = FakeStream() if 'aplay' in argv else None
        self.code = code
        self.killed = False

    def poll(self):
        return self.code

    def terminate(self):
        self.killed = True

    def wait(self, timeout=None):
        return 0


class Clock:
    """A monotonic clock the test drives by hand."""

    def __init__(self):
        self.t = 100.0
        self.sleeps = []

    def now(self):
        return self.t

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.t += seconds


def pcm(level=.3, frames=320):
    return b''.join(struct.pack('<h', int(level * 32767)) for _ in range(frames))


class SshTests(unittest.TestCase):
    def setUp(self):
        import os
        import tempfile
        from pathlib import Path
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.key = Path(temp.name) / 'id_ed25519'
        self.key.write_text('not-a-real-key\n')
        self.previous = os.environ.get('AGENT_SSH_KEY')
        os.environ['AGENT_SSH_KEY'] = str(self.key)
        self.addCleanup(lambda: os.environ.__setitem__('AGENT_SSH_KEY', self.previous)
                        if self.previous is not None else os.environ.pop('AGENT_SSH_KEY', None))

    def test_key_comes_from_the_environment(self):
        import link
        argv = link.ssh_argv('uptime')
        self.assertEqual(argv[argv.index('-i')+1], str(self.key))
        self.assertIn('pollen@reachy-mini.local', argv)
        self.assertEqual(argv[-1], 'uptime')

    def test_missing_key_says_what_to_set(self):
        import os
        import link
        os.environ.pop('AGENT_SSH_KEY')
        with self.assertRaises(RuntimeError) as caught:
            link.ssh_key()
        self.assertIn('AGENT_SSH_KEY', str(caught.exception))

    def test_capture_and_playback_commands_match_the_devices(self):
        import link
        factory = FakeProcessFactory(stdout=pcm())
        original = link.subprocess.Popen
        link.subprocess.Popen = factory.process
        try:
            link.open_capture()
            link.open_playback()
        finally:
            link.subprocess.Popen = original
        capture, playback = [' '.join(a) for a, _ in factory.started]
        self.assertIn('arecord -q -D reachymini_audio_src', capture)
        self.assertIn('-c 2', capture)
        self.assertIn('-t raw', capture)
        self.assertIn('aplay -q -D reachymini_audio_sink', playback)
        self.assertIn('--buffer-time=100000', playback)
        self.assertIn('-r 16000', playback)
        self.assertIn('-c 2', playback)


class FakeProcessFactory:
    """Stands in for subprocess.Popen and remembers every command line."""

    def __init__(self, stdout=b'', code=None):
        self.stdout = stdout
        self.code = code
        self.started = []

    def process(self, argv, **kwargs):
        self.started.append((argv, kwargs))
        process = FakeProcess(argv, self.stdout, self.code)
        if kwargs.get('stdin') == subprocess.PIPE and process.stdin is None:
            process.stdin = FakeStream()
        return process


class LinkTests(unittest.TestCase):
    def setUp(self):
        import os
        import tempfile
        from pathlib import Path
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.key = Path(temp.name) / 'id_ed25519'
        self.key.write_text('key\n')
        os.environ['AGENT_SSH_KEY'] = str(self.key)

    def test_read_frames_pads_a_short_read_and_names_the_device(self):
        import link
        data = link.read_frames(FakeProcess(['arecord'], pcm(frames=8)))
        self.assertEqual(len(data), link.FRAMES*link.CAPTURE_CHANNELS*2)
        self.assertEqual(data[-2:], b'\x00\x00')
        dead = FakeProcess(['arecord'], pcm(frames=4), code=1)
        with self.assertRaises(RuntimeError) as caught:
            link.read_frames(dead)
        self.assertIn('arecord', str(caught.exception))
        self.assertIn('reachymini_audio_src', str(caught.exception))

    def test_mic_channel_selects_the_processed_tap(self):
        import link
        stereo = np.zeros(link.FRAMES*2, dtype='<i2')
        stereo[1::2] = 1000
        mono = np.frombuffer(link.mono(stereo), '<i2')
        self.assertTrue(np.all(mono == 1000))

    def test_pacer_knows_the_played_position(self):
        import link
        clock = Clock()
        pacer = link.Pacer(now=clock.now, sleep=clock.sleep)
        process = FakeProcess(['aplay'])
        block = np.full(link.FRAMES, .2, dtype='float32')
        pacer.feed(process, block)
        # One 20 ms chunk written means the device holds it plus its buffer.
        self.assertEqual(pacer.played_samples(), 0)
        for _ in range(10):
            pacer.feed(process, block)
        self.assertEqual(pacer.played_samples(), 6*link.FRAMES)
        self.assertAlmostEqual(clock.sleeps[0], .02, places=6)
        self.assertEqual(len(process.stdin.written), 11*link.PLAYBACK_BYTES)

    def test_pacer_writes_stereo_but_keeps_positions_in_ms_of_audio(self):
        import link
        clock = Clock()
        pacer = link.Pacer(now=clock.now, sleep=clock.sleep)
        process = FakeProcess(['aplay'])
        block = np.full(link.FRAMES, .2, dtype='float32')
        pacer.feed(process, block)
        data = np.frombuffer(process.stdin.written, '<i2')
        self.assertEqual(len(data), link.FRAMES * 2)
        self.assertTrue(np.all(data[0::2] == data[1::2]))
        self.assertAlmostEqual(clock.sleeps[0], .02, places=6)
        for _ in range(10):
            pacer.feed(process, block)
        self.assertEqual(pacer.played_samples(), 6*link.FRAMES)
        self.assertAlmostEqual(pacer.played_seconds(), .12, places=6)
        self.assertEqual(len(process.stdin.written), 11*link.PLAYBACK_BYTES)

    def test_pacer_reset_forgets_the_previous_reply(self):
        import link
        clock = Clock()
        pacer = link.Pacer(now=clock.now, sleep=clock.sleep)
        block = np.full(link.FRAMES, .2, dtype='float32')
        for _ in range(20):
            pacer.feed(FakeProcess(['aplay']), block)
        pacer.reset()
        self.assertEqual(pacer.played_samples(), 0)
        self.assertEqual(pacer.played_seconds(), 0)


class SessionTests(unittest.TestCase):
    def setUp(self):
        import os
        import tempfile
        from pathlib import Path
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        key = Path(temp.name) / 'id_ed25519'
        key.write_text('key\n')
        os.environ['AGENT_SSH_KEY'] = str(key)
        import link
        self.link = link
        self.factory = FakeProcessFactory()
        self.original_run = link.subprocess.run
        self.original_popen = link.subprocess.Popen
        link.subprocess.run = lambda argv, **kw: self.record_run(argv)
        link.subprocess.Popen = self.factory.process

    def record_run(self, argv):
        import subprocess
        self.factory.started.append((argv, {}))
        return subprocess.CompletedProcess(argv, 0, stdout='ok', stderr='')

    def tearDown(self):
        self.link.subprocess.run = self.original_run
        self.link.subprocess.Popen = self.original_popen

    def commands(self):
        return [' '.join(a) for a, _ in self.factory.started]

    def test_setup_stops_the_app_kit_and_locks_then_wakes(self):
        session = self.link.setup()
        joined = ' '.join(self.commands())
        self.assertIn('/api/apps/stop-current-app', joined)
        self.assertIn("pkill -f '^/home/pollen/maipai-agent/.venv/bin/python'", joined)
        self.assertIn('flock', joined)
        self.assertIn('/tmp/maipai-agent.lock', joined)
        self.assertIn('/api/motors/set_mode/enabled', joined)
        self.assertIn('/api/move/play/wake_up', joined)
        self.assertIsNotNone(session.lock)

    def test_restore_sleeps_disables_releases_and_restarts(self):
        session = self.link.setup()
        result = self.link.restore(session)
        joined = ' '.join(self.commands())
        self.assertIn('/api/move/play/goto_sleep', joined)
        self.assertIn('/api/motors/set_mode/disabled', joined)
        self.assertIn('cd ~/maipai-agent', joined)
        self.assertIn('nohup setsid bash run.sh', joined)
        self.assertTrue(result['released'])
        self.assertTrue(any('flock' in c for c in self.commands()))

    def test_hold_lock_runs_flock_with_cat_and_release_closes_stdin_first(self):
        session = self.link.setup()
        entry = next(item for item in self.factory.started if 'flock' in item[0][-1])
        self.assertEqual(entry[0][-1], 'exec flock -w 30 /tmp/maipai-agent.lock cat')
        self.assertEqual(entry[1]['stdin'], subprocess.PIPE)
        lock = session.lock
        self.assertIsNotNone(lock.process.stdin)
        self.assertFalse(lock.process.stdin.closed)
        self.assertTrue(lock.release())
        self.assertTrue(lock.process.stdin.closed)
        self.assertTrue(lock.process.killed)

    def test_close_shuts_both_pipes(self):
        capture = FakeProcess(['arecord'])
        playback = FakeProcess(['aplay'])
        self.link.close(capture, playback)
        self.assertTrue(capture.stdout.closed)
        self.assertTrue(playback.stdin.closed)


if __name__ == '__main__':
    unittest.main()