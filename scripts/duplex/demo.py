#!/usr/bin/env python3
# Intent: Compare three overlap policies with local speech assets and the processed Reachy mic.
"""Isolated Slice 1 bench. No robot connection until the explicit `live` command."""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import wave
from itertools import pairwise
from pathlib import Path

from policy import Evidence, State, step

RATE = 16000
BLOCK = 512
SCRIPT = (
    'There is a little garden beside the path where we can sit and watch the birds. '
    'In the morning the leaves catch the light and the whole place feels different. '
    'We could bring a book and take our time before walking back along the river.'
)
# The pace ladder of one word, written by prepare() and loaded by Player().
PACES = (1, .98, .96, .94, .92)
# Two streams on one model, each started half an encoder chunk later: a short word that ends near a
# 320 ms chunk edge is missed by one stream and caught by the other.
PHASES = 2
CHUNK_SAMPLES = 5120
STOP_PHRASES = ('stop', 'stop it', 'quiet', 'be quiet', 'enough', 'cancel', 'hush')


def read_audio(path, channel=0):
    import numpy as np
    with wave.open(str(path), 'rb') as w:
        if w.getsampwidth() != 2 or not 0 <= channel < w.getnchannels():
            raise ValueError('Unsupported WAV format or channel; use PCM16 and an existing channel')
        rate = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), '<i2').reshape(-1, w.getnchannels())
        x = x[:, channel].astype('float32') / 32768
    if rate == RATE:
        return x.astype('float32')
    from scipy.signal import resample_poly
    divisor = math.gcd(rate, RATE)
    return resample_poly(x, RATE // divisor, rate // divisor).astype('float32')


def write_audio(path, samples):
    import numpy as np
    with wave.open(str(path), 'wb') as w:
        w.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
        w.writeframes((np.clip(samples, -1, 1) * 32767).astype('<i2').tobytes())


def render(text, stem):
    subprocess.run(['swift', str(Path(__file__).with_name('render.swift')), text,
                    str(stem.with_suffix('.caf')), str(stem.with_suffix('.json'))], check=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(stem.with_suffix('.caf')),
                    '-ar', str(RATE), '-ac', '1', str(stem.with_suffix('.wav'))], check=True)
    marks = json.loads(stem.with_suffix('.json').read_text())
    scale = RATE / (marks['sample_rate'] * marks['bytes_per_frame'])
    words = [{'text': w['text'], 'start': round(w['byte_offset'] * scale),
              'text_offset': w['text_offset']} for w in marks['words']]
    audio = read_audio(stem.with_suffix('.wav'))
    if not words or any(a['start'] >= b['start'] for a, b in pairwise(words)):
        raise ValueError('Speech marks are not ordered; choose another installed macOS voice')
    if words[-1]['start'] >= len(audio):
        raise ValueError('Speech marks exceed the clip; choose another installed macOS voice')
    return audio, words


def variant_name(word_index, pace):
    """The wav file prepare() writes for one word at one pace."""
    return f'word-{word_index}-pace-{round(pace*100):03d}.wav'


def prepare(directory):
    """Render in context, then substitute the final word of an ellipsis take at yield."""
    directory.mkdir(parents=True, exist_ok=True)
    audio, words = render(SCRIPT, directory / 'reply')
    clause = 0
    for i, word in enumerate(words):
        word['end'] = words[i+1]['start'] if i+1 < len(words) else len(audio)
        word['clause'] = clause
        # Render the entire prefix to retain linguistic context, keep only its last word.
        offset = word['text_offset'] + len(word['text'])
        prefix = SCRIPT[words[clause]['text_offset']:offset].rstrip('.,') + '...'
        tail, tail_marks = render(prefix, directory / 'take')
        tail = tail[tail_marks[-1]['start']:]
        write_audio(directory / f'trail-{i}.wav', tail)
        word['trail'] = f'trail-{i}.wav'
        # The pace ladder is written once here, so the robot only reads wavs.
        from maipai_bot_host.speech.pitch import shape_voice
        span = audio[word['start']:word['end']]
        for pace in PACES:
            write_audio(directory / variant_name(i, pace), shape_voice(span, RATE, 0, pace))
        if word['text'].endswith('.'):
            clause = i+1
    (directory / 'pack.json').write_text(json.dumps({'text': SCRIPT, 'words': words}, indent=2)+'\n')
    print(json.dumps({'prepared_words': len(words), 'seconds': len(audio)/RATE}))


class Detector:
    """Local Silero frame probabilities, avoiding segment-end hangover as voice evidence."""
    def __init__(self, vad_path, kws_dir=None, keywords=None):
        import numpy as np
        import onnxruntime as ort
        options = ort.SessionOptions()
        options.intra_op_num_threads = 1
        options.inter_op_num_threads = 1
        self.vad = ort.InferenceSession(str(vad_path), options, providers=['CPUExecutionProvider'])
        self.state = np.zeros((2, 1, 128), dtype='float32')
        self.context = np.zeros((1, 64), dtype='float32')
        self.kws = None
        if kws_dir:
            import sherpa_onnx
            root = Path(kws_dir)
            missing = [name for name in ('tokens.txt', 'encoder-epoch-12-avg-2-chunk-16-left-64.int8.onnx',
                                         'decoder-epoch-12-avg-2-chunk-16-left-64.int8.onnx',
                                         'joiner-epoch-12-avg-2-chunk-16-left-64.int8.onnx')
                       if not (root / name).is_file()]
            if missing:
                raise RuntimeError(f'The keyword model folder {root} has no {", ".join(missing)}; run setup-robot.sh, then retry')
            suffix = 'epoch-12-avg-2-chunk-16-left-64.int8.onnx'
            self.kws = sherpa_onnx.KeywordSpotter(
                tokens=str(root / 'tokens.txt'),
                encoder=str(root / f'encoder-{suffix}'),
                decoder=str(root / f'decoder-{suffix}'),
                joiner=str(root / f'joiner-{suffix}'),
                keywords_file=str(keywords or Path(__file__).with_name('stop-keywords.txt')),
                keywords_threshold=.15, keywords_score=1.0, num_threads=1, provider='cpu')
            self.streams = [(self.kws.create_stream(), k * CHUNK_SAMPLES // PHASES)
                            for k in range(PHASES)]

    def accept(self, block):
        import numpy as np
        x = np.concatenate((self.context, block.reshape(1, -1)), axis=1)
        probability, self.state = self.vad.run(None, {'input': x, 'state': self.state,
                                                    'sr': np.array(RATE, dtype='int64')})
        self.context = x[:, -64:]
        tag = self._tag(block) if self.kws else None
        stop = bool(tag and tag.strip().lstrip('@').replace('_', ' ') in STOP_PHRASES)
        return float(probability.flat[0]) >= .5, stop

    def _tag(self, block):
        """Feed every staggered stream and return the first phrase any of them accepts."""
        found = None
        for slot, (stream, skip) in enumerate(self.streams):
            piece = block
            if skip:
                dropped = min(skip, len(block))
                piece = block[dropped:]
                self.streams[slot] = (stream, skip - dropped)
            if len(piece):
                stream.accept_waveform(RATE, piece)
            found = found or self._decode(stream)
        return found

    def _decode(self, stream):
        while self.kws.is_ready(stream):
            self.kws.decode_stream(stream)
            tag = self.kws.get_result(stream)
            if tag:
                return tag
        return None


def recorded_evidence(path, vad_path, channel=0):
    """Replay the original clock, not a fabricated syllable/phrase annotation."""
    import numpy as np
    detector = Detector(vad_path)
    audio = read_audio(path, channel)
    for i in range(0, len(audio), BLOCK):
        block = np.pad(audio[i:i+BLOCK], (0, max(0, i+BLOCK-len(audio))))
        voiced, stop = detector.accept(block)
        t = (i+BLOCK)/RATE
        db = 20*math.log10(max(1e-6, float(np.sqrt(np.mean(block**2)))))
        boundary = int(t/.2) != int((t-BLOCK/RATE)/.2)
        yield Evidence(t, voiced, db, boundary, stop)


class Player:
    """Word-indexed output, with prepared WSOLA variants and rendered ellipsis tails.

    Native word starts are the cut points. There is at most one 32 ms device
    block queued; stop clears the current word and tail immediately. The
    spoken ellipsis is a listening candidate, not a claim of naturalness.
    """
    def __init__(self, directory):
        import numpy as np
        pack = json.loads((directory / 'pack.json').read_text())
        self.words = pack['words']
        self.variants, self.tails = [], []
        for i, word in enumerate(self.words):
            missing = [variant_name(i, pace) for pace in PACES
                       if not (directory / variant_name(i, pace)).is_file()]
            if missing:
                raise RuntimeError(f'The pack {directory} has no {", ".join(missing)}; run prepare again on a Mac, then copy it over')
            self.variants.append([read_audio(directory / variant_name(i, pace)) for pace in PACES])
            self.tails.append(read_audio(directory / word['trail']))
        self.index = 0
        self.offset = 0
        self.current = np.empty(0, dtype='float32')
        self.cut = False
        self.tail = False
        self.hold = False
        self.finished = False
        self.restart = 0
        self.played_samples = 0

    def boundary_soon(self):
        return not self.hold and len(self.current)-self.offset <= BLOCK

    def output(self, action):
        import numpy as np
        out = np.zeros(BLOCK, dtype='float32')
        if action.event in ('stop', 'drop'):
            self.hold, self.finished = True, True
            self.current = np.empty(0, dtype='float32')
            return out
        if action.event == 'resume':
            self.index, self.offset = self.restart, 0
            self.current = np.empty(0, dtype='float32')
            self.hold, self.cut, self.tail = False, False, False
        if action.event == 'trail':
            self.cut = True
        position = 0
        while position < BLOCK and not self.hold:
            if self.offset >= len(self.current):
                if self.tail:
                    self.hold = True
                    break
                if self.index >= len(self.words):
                    self.hold, self.finished = True, True
                    break
                self.restart = self.words[self.index]['clause']
                if self.cut:
                    self.current, self.tail = self.tails[self.index], True
                    self.cut = False
                else:
                    variant = max(0, min(len(PACES)-1, round((1-action.pace)/.02)))
                    self.current = self.variants[self.index][variant]
                self.index += 1
                self.offset = 0
            n = min(BLOCK-position, len(self.current)-self.offset)
            out[position:position+n] = self.current[self.offset:self.offset+n] * action.gain
            self.offset += n
            position += n
            self.played_samples += n
        return out


def open_alsa(input_device, output_device, channels, out_channels, period_time, buffer_time):
    """One arecord and one aplay, both raw S16_LE at 16 kHz on named ALSA devices."""
    capture = subprocess.Popen(
        ['arecord', '-q', '-D', input_device, '-t', 'raw', '-f', 'S16_LE', '-r', str(RATE),
         '-c', str(channels), '--period-time', str(period_time), '--buffer-time', str(buffer_time)],
        stdout=subprocess.PIPE)
    playback = subprocess.Popen(
        ['aplay', '-q', '-D', output_device, '-t', 'raw', '-f', 'S16_LE', '-r', str(RATE),
         '-c', str(out_channels), '--period-time', str(period_time), '--buffer-time', str(buffer_time)],
        stdin=subprocess.PIPE)
    return capture, playback


def alsa_frames(process, name):
    """Read exactly BLOCK frames, padded with zeros when the pipe gives less."""
    data = process.stdout.read(BLOCK * 2)
    if len(data) < BLOCK * 2:
        if process.poll() is not None:
            raise RuntimeError(f'{name} stopped after {len(data)} bytes; check the ALSA device and retry')
        data = data + b'\x00' * (BLOCK * 2 - len(data))
    return data


def alsa_write(process, samples):
    """Hand one block of float samples to aplay as interleaved PCM16."""
    import numpy as np
    process.stdin.write((np.clip(samples, -1, 1) * 32767).astype('<i2').tobytes())
    if process.poll() is not None:
        raise RuntimeError('aplay stopped; check the ALSA output device and retry')


def stop_alsa(capture, playback):
    """Close both pipes so arecord and aplay see end of input and exit."""
    for process in (capture, playback):
        try:
            if process.stdout is not None:
                process.stdout.close()
            if process.stdin is not None:
                process.stdin.close()
        except OSError:
            pass


def live(args):
    import queue

    import numpy as np
    detector = Detector(args.vad, args.kws, args.keywords)
    player = Player(args.pack)
    state = State()
    reports = queue.SimpleQueue()
    errors = queue.SimpleQueue()
    ticks = 0
    capture, playback = open_alsa(args.input, args.output, args.channels, args.out_channels,
                                  args.period_time, args.buffer_time)

    def report(action, voiced, db):
        reports.put({'t': action.t, 'event': action.event, 'pace': action.pace,
                     'gain': action.gain, 'voiced': voiced, 'level_db': db,
                     'word_index': player.index, 'played_samples': player.played_samples})

    # Nothing is recorded: numeric evidence only. Device choice is explicit, no default mic.
    try:
        while True:
            try:
                raw = alsa_frames(capture, 'arecord')
                ticks += 1
                stereo = np.frombuffer(raw, '<i2').reshape(-1, args.channels).astype('float32') / 32768
                block = stereo[:, args.channel].copy()
                voiced, stop = detector.accept(block)
                db = 20*math.log10(max(1e-6, float(np.sqrt(np.mean(block**2)))))
                state, action = step(state, Evidence(ticks*BLOCK/RATE, voiced, db,
                                                     player.boundary_soon(), stop), args.policy)
                alsa_write(playback, player.output(action))
                report(action, voiced, db)
            except queue.Empty:
                pass
            if player.finished:
                break
            try:
                print(json.dumps(reports.get(timeout=.1)), flush=True)
            except queue.Empty:
                pass
    finally:
        stop_alsa(capture, playback)
    while not reports.empty():
        print(json.dumps(reports.get()), flush=True)
    if not errors.empty():
        raise RuntimeError(errors.get())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    prep = commands.add_parser('prepare', help='Mac only: render assets without playing audio')
    prep.add_argument('--pack', type=Path, default=Path('.runs/duplex-pack'))
    replay = commands.add_parser('trace', help='Replay private WAV evidence without audio hardware')
    replay.add_argument('wav', type=Path)
    replay.add_argument('--vad', type=Path, required=True)
    replay.add_argument('--channel', type=int, default=0)
    replay.add_argument('--policy', choices=['stop', 'duck', 'graded'], default='graded')
    commands.add_parser('devices', help='List local ALSA cards and devices; does not open audio')
    run = commands.add_parser('live', help='Coordinator only: open selected robot audio devices')
    run.add_argument('--pack', type=Path, required=True)
    run.add_argument('--vad', type=Path, required=True)
    run.add_argument('--kws', type=Path, required=True)
    run.add_argument('--keywords', type=Path, default=Path(__file__).with_name('stop-keywords.txt'))
    run.add_argument('--input', default='reachymini_audio_src', help='ALSA capture device name')
    run.add_argument('--output', default='reachymini_audio_sink', help='ALSA playback device name')
    run.add_argument('--channels', type=int, default=2)
    run.add_argument('--channel', type=int, default=0, help='Processed channel, never raw mic taps')
    run.add_argument('--out-channels', type=int, default=2)
    run.add_argument('--period-time', type=int, default=32000, help='ALSA period in microseconds')
    run.add_argument('--buffer-time', type=int, default=128000, help='ALSA buffer in microseconds')
    run.add_argument('--policy', choices=['stop', 'duck', 'graded'], required=True)
    args = parser.parse_args()
    try:
        if args.command == 'prepare':
            prepare(args.pack)
        elif args.command == 'trace':
            state = State()
            for e in recorded_evidence(args.wav, args.vad, args.channel):
                state, a = step(state, e, args.policy)
                print(json.dumps(vars(a)))
        elif args.command == 'devices':
            subprocess.run(['aplay', '-l'], check=False)
            subprocess.run(['arecord', '-l'], check=False)
        else:
            if not 0 <= args.channel < args.channels:
                parser.error('Processed channel is outside the input; select a valid channel')
            live(args)
    except (ValueError, RuntimeError, OSError, ImportError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f'Demo failed: {exc}. Check local assets, dependencies, and audio devices; retry.\n')


if __name__ == '__main__':
    main()