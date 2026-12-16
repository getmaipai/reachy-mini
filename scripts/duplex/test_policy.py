"""Offline behavioral traces. Private WAV evidence is never a checked-in fixture."""
import math
import unittest
from pathlib import Path

from policy import Evidence, State, step


def trace(duration, *, policy='graded', voiced_until=None, boundary_every=0.2):
    state = State()
    rows = []
    for i in range(round(duration / 0.032)):
        t = (i + 1) * 0.032
        voiced = voiced_until is None or t <= voiced_until
        boundary = int(t / boundary_every) != int((t - 0.032) / boundary_every)
        state, action = step(state, Evidence(t, voiced, -25, boundary=boundary), policy)
        rows.append(action)
    return rows


class PolicyTests(unittest.TestCase):
    def test_syllable_is_unchanged(self):
        rows = trace(1.5, voiced_until=0.24)
        self.assertTrue(all(a.pace == 1 and a.gain == 1 and a.event == 'play' for a in rows))

    def test_persistence_slows_then_yields_at_boundary(self):
        rows = trace(1.1)
        self.assertTrue(any(0.91 <= a.pace < 0.99 for a in rows))
        cuts = [a for a in rows if a.event == 'trail']
        self.assertEqual(len(cuts), 1)
        self.assertLessEqual(cuts[0].t, 0.9)
        self.assertTrue(all(a.gain == 1 for a in rows))

    def test_backoff_revokes_cut_and_eases_back(self):
        rows = trace(1.8, voiced_until=0.72, boundary_every=1.0)
        self.assertTrue(any(a.pending for a in rows))
        self.assertFalse(any(a.event == 'trail' for a in rows))
        self.assertAlmostEqual(rows[-1].pace, 1, places=2)

    def test_phrase_resumes_sentence_drops(self):
        self.assertIn('resume', [a.event for a in trace(2.5, voiced_until=1.0)])
        events = [a.event for a in trace(5, voiced_until=3.0)]
        self.assertIn('drop', events)
        self.assertNotIn('resume', events)

    def test_stop_word_is_immediate_and_terminal_in_every_mode(self):
        for mode in ('graded', 'duck', 'stop'):
            state, a = step(State(), Evidence(.032, False, -60, stop=True), mode)
            self.assertEqual(a.event, 'stop')
            _, a = step(state, Evidence(.064, False, -60), mode)
            self.assertEqual(a.event, 'hold')

    def test_comparisons_are_distinct(self):
        self.assertEqual(trace(.1, policy='stop')[0].event, 'stop')
        self.assertEqual(trace(.1, policy='duck')[0].gain, .25)
        self.assertTrue(all(a.gain == 1 for a in trace(.5, policy='duck', voiced_until=.1)[4:]))

    def test_time_must_advance(self):
        with self.assertRaises(ValueError):
            step(State(t=1), Evidence(.5, False, -60))

    def test_level_trend_changes_continuous_response(self):
        states = [State(), State()]
        actions = []
        for i in range(16):
            actions = []
            for k in range(2):
                states[k], a = step(states[k], Evidence((i+1)*.032, True, -40+i*k))
                actions.append(a)
        self.assertLess(actions[1].pace, actions[0].pace)

    def test_recorded_person_traces(self):
        # Explicit opt-in so CI without private recordings still runs the synthetic suite.
        import os
        root = os.environ.get('DUPLEX_RECORDINGS')
        if not root:
            self.skipTest('Set DUPLEX_RECORDINGS=.runs/echo to test private captures')
        from demo import recorded_evidence
        paths = sorted(Path(root).glob('talk3-over-*.wav'))
        self.assertGreaterEqual(len(paths), 2)
        for path in paths:
            evidence = list(recorded_evidence(path, os.environ['DUPLEX_VAD']))
            self.assertTrue(any(e.voiced for e in evidence), path.name)
            # Replay the measured timeline; no transcript or audio is saved.
            for mode in ('graded', 'stop', 'duck'):
                state = State()
                actions = []
                for e in evidence:
                    state, action = step(state, e, mode)
                    actions.append(action)
                self.assertTrue(all(math.isfinite(a.pace) for a in actions))
                if mode == 'graded':
                    self.assertTrue(all(a.gain == 1 for a in actions))
                    self.assertTrue(any(a.event == 'trail' for a in actions), path.name)
                elif mode == 'stop':
                    self.assertEqual(sum(a.event == 'stop' for a in actions), 1)
                else:
                    self.assertTrue(any(a.gain == .25 for a in actions))




class PlaybackTests(unittest.TestCase):
    def setUp(self):
        import tempfile
        from demo import PACES, Player, variant_name, write_audio
        import numpy as np
        import json
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        words = [{'start': i*800, 'end': (i+1)*800, 'clause': 0,
                  'trail': f'trail-{i}.wav'} for i in range(3)]
        write_audio(root/'reply.wav', np.full(2400, .2, dtype='float32'))
        for i in range(3):
            write_audio(root/f'trail-{i}.wav', np.full(640, .1, dtype='float32'))
            for pace in PACES:
                # A slower pace runs longer, so each variant is distinguishable by length.
                write_audio(root/variant_name(i, pace), np.full(round(640/pace), .2, dtype='float32'))
        (root/'pack.json').write_text(json.dumps({'words': words}))
        self.player = Player(root)

    def test_cut_uses_boundary_and_rendered_tail(self):
        from policy import Action
        import numpy as np
        self.player.output(Action(.032))
        out = self.player.output(Action(.064, 'trail'))
        # The prepared word finishes inside this block, then the rendered tail starts.
        word = self.player.variants[0][0]
        left = max(0, len(word) - 512)
        self.assertTrue(np.allclose(out[:left], word[-left:] if left else word[:0], atol=.0001))
        self.assertTrue(np.allclose(out[left:left+640], .1, atol=.0001))
        self.player.output(Action(.096, 'hold'))
        self.assertTrue(self.player.hold)
        out = self.player.output(Action(.128, 'resume'))
        # A resume restarts the clause at word 0, whose slowest variant is the longest wav.
        self.assertTrue(np.allclose(out, .2, atol=.0001))
        self.assertEqual(self.player.index, 1)

    def test_stop_clears_word_and_tail(self):
        from policy import Action
        import numpy as np
        self.player.output(Action(.032))
        out = self.player.output(Action(.064, 'stop'))
        self.assertTrue(np.all(out == 0))
        self.assertTrue(self.player.finished)

    def test_pace_selects_a_prepared_variant(self):
        from policy import Action
        self.player.output(Action(.032, pace=1.0))
        self.assertEqual(len(self.player.variants[0]), 5)
        # PACES runs fastest first, so each slower variant of a word is longer.
        lengths = [len(v) for v in self.player.variants[0]]
        self.assertEqual(lengths, sorted(lengths))
