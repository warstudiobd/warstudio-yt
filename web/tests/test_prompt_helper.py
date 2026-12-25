import importlib.util
import json
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "prompt_helper.py"
SPEC = importlib.util.spec_from_file_location("prompt_helper", SCRIPT)
prompt_helper = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(prompt_helper)

EXPECTED = ["/idea", "/hook", "/script", "/storyboard", "/caption"]


class PromptHelperTests(unittest.TestCase):
    def test_contract_file_exists_and_parses(self):
        self.assertTrue(prompt_helper.CONTRACT_PATH.is_file(), "canonical contract JSON must exist")
        contract = prompt_helper.load_contract()
        self.assertEqual(contract["channel"], "warstudio-yt")
        self.assertEqual(contract["language"], "bn")

    def test_kids_sheru_category_config(self):
        """The kids category config drives the dashboard badge (batch_size_per_run)."""
        path = Path(__file__).resolve().parents[2] / "prompts" / "kids_sheru_shorts.json"
        self.assertTrue(path.is_file(), "prompts/kids_sheru_shorts.json must exist")
        config = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(config["channel"], "warstudio-kids-sheru")
        self.assertEqual(config["batch_size_per_run"], 5)
        self.assertEqual(config["audience"], "kids_family_safe")
        # same five-command contract as the horror channel
        self.assertEqual(list(config["commands"].keys()), EXPECTED)
        self.assertEqual(config["output_contract"], EXPECTED)

    def test_validate_order_accepts_canonical_contract(self):
        contract = prompt_helper.load_contract()
        self.assertEqual(prompt_helper.validate_order(contract), EXPECTED)

    def test_validate_order_rejects_wrong_order(self):
        contract = {"output_contract": ["/hook", "/idea"], "commands": {}}
        with self.assertRaisesRegex(ValueError, "output_contract"):
            prompt_helper.validate_order(contract)

    def test_build_chain_emits_all_commands_in_order(self):
        contract = prompt_helper.load_contract()
        chain = prompt_helper.build_chain(contract)
        positions = [chain.index(command) for command in EXPECTED]
        self.assertTrue(all(position >= 0 for position in positions))
        self.assertEqual(positions, sorted(positions))

    def test_build_chain_appends_context(self):
        contract = prompt_helper.load_contract()
        chain = prompt_helper.build_chain(contract, context="Previous episode: The Signal")
        self.assertIn("Previous episode: The Signal", chain)
        self.assertIn("avoid duplicates", chain)

    def test_build_command_prompt_targets_one_step(self):
        contract = prompt_helper.load_contract()
        prompt = prompt_helper.build_command_prompt(contract, "/hook")
        self.assertIn("/hook", prompt)
        self.assertIn("3-second", prompt)
        self.assertNotIn("/storyboard", prompt)

    def test_build_command_prompt_rejects_unknown(self):
        contract = prompt_helper.load_contract()
        with self.assertRaisesRegex(ValueError, "Unknown prompt command"):
            prompt_helper.build_command_prompt(contract, "/publish")

    def test_main_prints_chain_and_single_command(self):
        import io
        from contextlib import redirect_stdout

        with redirect_stdout(io.StringIO()) as out:
            code = prompt_helper.main([])
        self.assertEqual(code, 0)
        for command in EXPECTED:
            self.assertIn(command, out.getvalue())

        with redirect_stdout(io.StringIO()) as out:
            code = prompt_helper.main(["--command", "/caption"])
        self.assertEqual(code, 0)
        self.assertIn("/caption", out.getvalue())


if __name__ == "__main__":
    unittest.main()
