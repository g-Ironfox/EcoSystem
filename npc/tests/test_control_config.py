from pathlib import Path
import unittest

from npc.control import Config, validate_algorithm


class AlgorithmConfigTests(unittest.TestCase):
    def test_default_policy_matches_decide_contract(self):
        source = Path(__file__).parents[1].joinpath('farm_policy.ag').read_text(encoding='utf-8')
        validate_algorithm(source)
        config = Config(enabled=True, room='meadow', speed=40.0, tick_hz=10.0, seed=0, algorithm=source)
        self.assertEqual(Config.model_validate_json(config.model_dump_json()), config)

    def test_policy_must_export_decide_with_action_return_type(self):
        with self.assertRaisesRegex(ValueError, 'decide'):
            validate_algorithm('int main() { return 0; }')

    def test_policy_size_is_bounded(self):
        with self.assertRaisesRegex(ValueError, '不能超过'):
            validate_algorithm(' ' * 32_001)


if __name__ == '__main__':
    unittest.main()
