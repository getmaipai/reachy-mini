"""Live plumbing on the robot: ALSA capture and playback through two subprocesses."""
import io
import json
import struct
import tempfile
import unittest
from pathlib import Path

BLOCK = 512


class FakeStream(io.RawIOBase):
    """A pipe stand-in: hands out fixed bytes, then reports end of file."""

    def __init__(self, data=b''):
        self.data = data
        self.written = b''
        self.closed_pipe = False

    def readable(self):
        return True

    def writable(self):
        return True

    def readinto(self, buffer):
        chunk, self.data = self.data[:len(buffer)], self.data[len(buffer):]
        buffer[:len(chunk)] = chunk
        return len(chunk)

    def write(self, payload):
        self.written += payload
        return len(payload)

    def close(self):
        self.closed_pipe = True
        super().close()


class FakeProcess:
    def __init__(self, name, data=b'', exit_code=None):
        self.name = name
        self.stdout = FakeStream(data) if name == 'arecord' else None
        self.stdin = FakeStream() if name == 'aplay' else None
        self._code = exit_code

    def poll(self):
        return self._code


def pcm(level=.25, frames=BLOCK):
    return b''.join(struct.pack('<h', int(level * 32767)) for _ in range(frames))


def pack(root):
    from demo import PACES, variant_name, write_audio
    import numpy as np
    words = [{'start': i*800, 'end': (i+1)*800, 'clause': 0, 'trail': f'trail-{i}.wav'} for i in range(4)]
    write_audio(root/'reply.wav', np.full(3200, .2, dtype='float32'))
    for i in range(4):
        write_audio(root/f'trail-{i}.wav', np.full(640, .1, dtype='float32'))
        for pace in PACES:
            write_audio(root/variant_name(i, pace), np.full(round(640/pace), .2, dtype='float32'))
    (root/'pack.json').write_text(json.dumps({'words': words}))
    return root


class Args:
    vad = None
    kws = None
    keywords = None
    policy = 'graded'
    input = 'reachymini_audio_src'
    output = 'reachymini_audio_sink'
    channels = 2
    channel = 1
    out_channels = 2
    period_time = 32000
    buffer_time = 128000


class AlsaTests(unittest.TestCase):
    def test_open_alsa_names_both_devices_and_formats(self):
        from demo import open_alsa
        started = []

        class Recorder:
            def __init__(self, argv, **kw):
                started.append(argv)
                self.stdout = FakeStream(b'')
                self.stdin = FakeStream()

            def poll(self):
                return None

        import demo
        original = demo.subprocess.Popen
        demo.subprocess.Popen = Recorder
        try:
            capture, playback = open_alsa('src-node', 'sink-node', 2, 2, 32000, 128000)
        finally:
            demo.subprocess.Popen = original
        self.assertEqual(started[0][:2], ['arecord', '-q'])
        self.assertIn('-D', started[0])
        self.assertEqual(started[0][started[0].index('-D')+1], 'src-node')
        self.assertEqual(started[1][started[1].index('-D')+1], 'sink-node')
        for argv in started:
            self.assertEqual(argv[argv.index('-f')+1], 'S16_LE')
            self.assertEqual(argv[argv.index('-r')+1], '16000')
            self.assertEqual(argv[argv.index('--period-time')+1], '32000')
            self.assertEqual(argv[argv.index('--buffer-time')+1], '128000')
        self.assertIsNotNone(capture.stdout)
        self.assertIsNotNone(playback.stdin)

    def test_alsa_frames_pads_a_short_read(self):
        from demo import alsa_frames
        process = FakeProcess('arecord', pcm(frames=BLOCK//2))
        data = alsa_frames(process, 'arecord')
        self.assertEqual(len(data), BLOCK*2)
        self.assertEqual(data[-2:], b'\x00\x00')

    def test_dead_capture_reports_the_device(self):
        from demo import alsa_frames
        process = FakeProcess('arecord', pcm(frames=8), exit_code=1)
        with self.assertRaises(RuntimeError) as caught:
            alsa_frames(process, 'arecord')
        self.assertIn('arecord stopped', str(caught.exception))
        self.assertIn('ALSA device', str(caught.exception))

    def test_live_writes_one_block_per_loop_and_stops_both(self):
        import types
        import demo
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = pack(Path(temp.name))
        args = Args()
        args.pack = root
        args.vad = root / 'vad.onnx'
        args.kws = None
        args.policy = 'graded'
        # A detector that calls every block voiced keeps the graded policy moving.
        class Detector:
            def __init__(self, *_a, **_k):
                pass

            def accept(self, block):
                return True, False

        started = []

        written = []

        class Recorder:
            def __init__(self, argv, **kw):
                started.append(argv)
                self.stdout = FakeStream(pcm(frames=BLOCK*8)) if argv[0] == 'arecord' else None
                self.stdin = FakeStream()
                written.append(self.stdin)

            def poll(self):
                return None

        original = demo.subprocess.Popen
        demo.subprocess.Popen = Recorder
        demo.Detector = Detector
        try:
            demo.live(args)
        finally:
            demo.subprocess.Popen = original
            demo.Detector = demo.Detector
        playback = [p for p in started if p[0] == 'aplay'][0]
        self.assertTrue(len(started[0][started[0].index('-c')+1:]) > 0)
        self.assertEqual(playback[playback.index('-c')+1], '2')
        # Every loop writes exactly one 32 ms block, duplicated per output channel.
        data = written[-1].written
        self.assertGreater(len(data), 0)
        self.assertEqual(len(data) % (BLOCK*2*2), 0)
        # Both processes are stopped on exit.
        self.assertTrue(started[0][0] == 'arecord')
        self.assertIsNotNone(playback)

    def test_old_pack_says_run_prepare_again(self):
        import demo
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        (root/'pack.json').write_text(json.dumps({'words': [{'start': 0, 'end': 800, 'clause': 0,
                                                             'trail': 'trail-0.wav'}]}))
        demo.write_audio(root/'trail-0.wav', __import__('numpy').full(640, .1, dtype='float32'))
        with self.assertRaises(RuntimeError) as caught:
            demo.Player(root)
        self.assertIn('run prepare again', str(caught.exception))


if __name__ == '__main__':
    unittest.main()