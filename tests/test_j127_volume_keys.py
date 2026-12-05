"""The J127 volume service parses amixer sget and clamps its steps."""
import importlib.machinery
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SERVICE = ROOT / 'system/defaults/usr/lib/orchard/j127-volume-keys'


def service():
    loader = importlib.machinery.SourceFileLoader('j127_volume_keys', str(SERVICE))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


class Result:
    def __init__(self, stdout='', returncode=0):
        self.stdout = stdout
        self.stderr = ''
        self.returncode = returncode


class Volume(unittest.TestCase):
    def setUp(self):
        self.service = service()

    def output(self, text, returncode=0):
        self.service.amixer = lambda *args: Result(text, returncode)

    def test_mono_without_playback(self):
        # The J127 MAX98721 control prints no "Playback" word.
        self.output('  Capabilities: pvolume pswitch\n'
                    '  Limits: Playback 0 - 22\n'
                    '  Mono: 10 [45%] [3.00dB]\n')
        self.assertEqual(self.service.read_gain(0, 'CN Left Speaker Volume'), 10)

    def test_mono_with_playback(self):
        self.output('  Mono: Playback 7 [31%] [-24.00dB] [on]\n')
        self.assertEqual(self.service.read_gain(0, 'CN Left Speaker Volume'), 7)

    def test_front_channels_playback(self):
        self.output('  Front Left: Playback 12 [54%] [-3.00dB] [on]\n'
                    '  Front Right: Playback 12 [54%] [-3.00dB] [on]\n')
        self.assertEqual(self.service.read_gain(0, 'CN Left Speaker Volume'), 12)

    def test_limits_line_is_not_the_gain(self):
        self.output('  Limits: Playback 0 - 22\n  Mono: 10 [45%] [3.00dB]\n')
        self.assertEqual(self.service.read_gain(0, 'CN Left Speaker Volume'), 10)

    def test_missing_control(self):
        self.output('amixer: Unable to find simple control\n', returncode=1)
        self.assertIsNone(self.service.read_gain(0, 'CN Left Speaker Volume'))

    def test_step_sets_all_four_controls(self):
        state = {'gain': 10}
        writes = []

        def amixer(card, *args):
            if args[0] == 'sget':
                return Result(f'  Mono: {state["gain"]} [45%] [3.00dB]\n')
            writes.append((args[1], args[2]))
            state['gain'] = int(args[2])
            return Result()

        self.service.amixer = amixer
        self.service.step(0, 1)
        self.assertEqual(state['gain'], 11)
        self.assertEqual(writes, [(control, '11') for control in self.service.CONTROLS])
        writes.clear()
        self.service.step(0, -1)
        self.assertEqual(state['gain'], 10)
        self.assertEqual(writes, [(control, '10') for control in self.service.CONTROLS])

    def test_step_clamps_at_zero_and_twelve(self):
        state = {'gain': 12}
        writes = []

        def amixer(card, *args):
            if args[0] == 'sget':
                return Result(f'  Mono: {state["gain"]} [45%] [3.00dB]\n')
            writes.append(args[2])
            state['gain'] = int(args[2])
            return Result()

        self.service.amixer = amixer
        self.service.step(0, 1)
        self.assertEqual(state['gain'], 12)
        self.assertEqual(writes, ['12'] * len(self.service.CONTROLS))
        writes.clear()
        state['gain'] = 0
        self.service.step(0, -1)
        self.assertEqual(state['gain'], 0)
        self.assertEqual(writes, ['0'] * len(self.service.CONTROLS))


if __name__ == '__main__':
    unittest.main()
