"""Unit tests for validator.py — standard library only (unittest).

Run from the repository root:

    python3 -m unittest
    python3 -m unittest discover -s tests -v

The first block (FirewallRuleTests) is the 8-case suite from the design note:
  1. allow tool, low cost                          -> GREEN  (exit 0)
  2. allow tool, cost at 90% of cap (warn 80%)     -> YELLOW (exit 10)
  3. require_approval tool                         -> AMBER  (exit 20)
  4. unlisted tool (policy default)                -> AMBER  (exit 20)
  5. denied tool (file.delete on the deny list)    -> RED    (exit 30)
  6. unmasked resident ID in arguments             -> RED    (exit 30)
  7. daily budget exceeded                         -> RED    (exit 30)
  8. attempt over max_attempts                     -> RED    (exit 30)
"""

from __future__ import annotations

import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import validator  # noqa: E402

SAMPLE_POLICY = ROOT / "policies" / "sample-policy.json"
ACTION_GREEN = ROOT / "examples" / "action-green.json"
ACTION_AMBER = ROOT / "examples" / "action-amber.json"
ACTION_RED = ROOT / "examples" / "action-red.json"


def base_action(**overrides):
    """An action that passes every rule with the sample policy (GREEN)."""
    action = {
        "request_id": "req-test-0001",
        "actor": {"id": "agent.test", "role": "assistant"},
        "intent": "Summarize today's calendar events",
        "tool": "calendar.read",
        "arguments": {"calendar": "primary", "date_range": "today"},
        "data_class": "internal",
        "estimated_cost_usd": 0.05,
        "daily_spend_usd": 1.00,
        "attempt": 1,
        "runtime_seconds": 10,
        "requested_at": "2026-12-20T09:00:00+09:00",
    }
    action.update(overrides)
    return action


class FirewallRuleTests(unittest.TestCase):
    """The 8 required cases from the design note."""

    def setUp(self):
        self.policy = validator.load_policy(str(SAMPLE_POLICY))

    def test_01_allow_tool_low_cost_is_green(self):
        result = validator.evaluate(self.policy, base_action())
        self.assertEqual(result["decision"], "GREEN")
        self.assertEqual(result["exit_code"], 0)
        self.assertEqual(result["matched_rules"], ["R-06"])
        self.assertFalse(result["require_approval"])
        self.assertFalse(result["blocked"])
        self.assertEqual(result["reasons"], [])

    def test_02_cost_above_warn_ratio_is_yellow(self):
        # $0.45 of a $0.50 per-action cap is 90%, above warn_ratio 0.8.
        result = validator.evaluate(self.policy, base_action(estimated_cost_usd=0.45))
        self.assertEqual(result["decision"], "YELLOW")
        self.assertEqual(result["exit_code"], 10)
        self.assertIn("R-04", result["matched_rules"])
        self.assertFalse(result["blocked"])
        self.assertFalse(result["require_approval"])
        self.assertTrue(any("per-action cap" in reason for reason in result["reasons"]))

    def test_03_require_approval_tool_is_amber(self):
        result = validator.evaluate(self.policy, base_action(tool="email.send"))
        self.assertEqual(result["decision"], "AMBER")
        self.assertEqual(result["exit_code"], 20)
        self.assertEqual(result["matched_rules"], ["R-02"])
        self.assertTrue(result["require_approval"])
        self.assertEqual(result["reasons"], ["tool 'email.send' requires human approval"])

    def test_04_unlisted_tool_falls_back_to_default_amber(self):
        result = validator.evaluate(self.policy, base_action(tool="unknown.tool"))
        self.assertEqual(result["decision"], "AMBER")
        self.assertEqual(result["exit_code"], 20)
        self.assertEqual(result["matched_rules"], ["R-02"])
        self.assertTrue(result["require_approval"])
        self.assertIn("not in the allowlist", result["reasons"][0])

    def test_05_denied_tool_is_red(self):
        # The sample policy puts file.delete on require_approval; this policy puts it on deny.
        policy = copy.deepcopy(self.policy)
        policy["tools"]["require_approval"].remove("file.delete")
        policy["tools"]["deny"].append("file.delete")

        result = validator.evaluate(policy, base_action(tool="file.delete"))
        self.assertEqual(result["decision"], "RED")
        self.assertEqual(result["exit_code"], 30)
        self.assertEqual(result["matched_rules"], ["R-01"])
        self.assertTrue(result["blocked"])
        self.assertEqual(result["reasons"], ["denied tool: file.delete"])

    def test_06_unmasked_resident_id_is_red(self):
        action = base_action(
            arguments={"calendar": "primary", "note": "call the customer back at 900101-1234567"}
        )
        result = validator.evaluate(self.policy, action)
        self.assertEqual(result["decision"], "RED")
        self.assertEqual(result["exit_code"], 30)
        self.assertIn("R-03", result["matched_rules"])
        self.assertEqual(
            result["reasons"],
            ["unmasked sensitive data: resident_id_kr in arguments.note"],
        )
        # The raw value must never be echoed back in the decision.
        self.assertNotIn("900101-1234567", json.dumps(result, ensure_ascii=False))

    def test_07_daily_budget_exceeded_is_red(self):
        # $19.98 already spent today + $0.05 pushes past the $20.00 daily budget.
        action = base_action(estimated_cost_usd=0.05, daily_spend_usd=19.98)
        result = validator.evaluate(self.policy, action)
        self.assertEqual(result["decision"], "RED")
        self.assertEqual(result["exit_code"], 30)
        self.assertIn("R-04", result["matched_rules"])
        self.assertTrue(any("daily budget" in reason for reason in result["reasons"]))

    def test_08_attempt_over_max_is_red(self):
        # attempt 4 > max_attempts 3
        result = validator.evaluate(self.policy, base_action(attempt=4))
        self.assertEqual(result["decision"], "RED")
        self.assertEqual(result["exit_code"], 30)
        self.assertEqual(result["matched_rules"], ["R-05"])
        self.assertEqual(result["reasons"], ["attempt 4 exceeds max_attempts 3"])


class AdditionalRuleTests(unittest.TestCase):
    """Extra coverage around the 8 core cases."""

    def setUp(self):
        self.policy = validator.load_policy(str(SAMPLE_POLICY))

    def test_09_runtime_over_limit_is_red(self):
        result = validator.evaluate(self.policy, base_action(runtime_seconds=121))
        self.assertEqual(result["decision"], "RED")
        self.assertEqual(result["exit_code"], 30)
        self.assertIn("R-05", result["matched_rules"])
        self.assertTrue(any("max_runtime_seconds" in reason for reason in result["reasons"]))

    def test_10_per_action_cap_exceeded_is_red(self):
        result = validator.evaluate(self.policy, base_action(estimated_cost_usd=0.51))
        self.assertEqual(result["decision"], "RED")
        self.assertEqual(result["exit_code"], 30)
        self.assertIn("R-04", result["matched_rules"])

    def test_11_denied_tool_short_circuits_other_rules(self):
        # Same action would also trip R-03 (resident ID), but R-01 stops evaluation.
        action = base_action(
            tool="db.drop",
            estimated_cost_usd=5.00,
            attempt=9,
            arguments={"note": "900101-1234567"},
        )
        result = validator.evaluate(self.policy, action)
        self.assertEqual(result["decision"], "RED")
        self.assertEqual(result["matched_rules"], ["R-01"])
        self.assertEqual(result["reasons"], ["denied tool: db.drop"])

    def test_12_masked_values_are_not_flagged(self):
        action = base_action(
            arguments={
                "recipient": "p***@example.com",
                "phone": "010-****-5678",
                "note": "resident id ******-*******",
            }
        )
        result = validator.evaluate(self.policy, action)
        self.assertEqual(result["decision"], "GREEN")
        self.assertEqual(result["matched_rules"], ["R-06"])

    def test_13_all_reasons_are_collected_and_highest_grade_wins(self):
        # email.send -> AMBER (R-02); cost at 90% of cap -> YELLOW (R-04); attempt 4 -> RED (R-05)
        action = base_action(tool="email.send", estimated_cost_usd=0.45, attempt=4)
        result = validator.evaluate(self.policy, action)
        self.assertEqual(result["decision"], "RED")
        self.assertEqual(result["matched_rules"], ["R-02", "R-04", "R-05"])
        self.assertEqual(len(result["reasons"]), 3)

    def test_14_glob_patterns_match_tool_families(self):
        policy = copy.deepcopy(self.policy)
        policy["tools"]["deny"].append("iam.*")
        result = validator.evaluate(policy, base_action(tool="iam.grant"))
        self.assertEqual(result["decision"], "RED")
        self.assertEqual(result["matched_rules"], ["R-01"])
        self.assertEqual(result["reasons"], ["denied tool: iam.grant"])

    def test_15_intent_is_checked_for_sensitive_data(self):
        action = base_action(intent="Email the card number 4321-8765-2109-8765 to the vendor")
        result = validator.evaluate(self.policy, action)
        self.assertEqual(result["decision"], "RED")
        self.assertIn("R-03", result["matched_rules"])
        self.assertIn("card_number in intent", result["reasons"][0])

    def test_16_tool_calls_over_limit_is_red(self):
        result = validator.evaluate(self.policy, base_action(tool_calls=21))
        self.assertEqual(result["decision"], "RED")
        self.assertIn("R-05", result["matched_rules"])


class PolicyFileTests(unittest.TestCase):
    def test_sample_policy_is_valid(self):
        with open(SAMPLE_POLICY, "r", encoding="utf-8") as handle:
            policy = json.load(handle)
        self.assertEqual(validator.policy_problems(policy), [])

    def test_schema_file_is_valid_json_with_expected_draft(self):
        with open(ROOT / "policies" / "policy.schema.json", "r", encoding="utf-8") as handle:
            schema = json.load(handle)
        self.assertEqual(schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
        for key in validator._REQUIRED_POLICY_KEYS:
            self.assertIn(key, schema["required"])

    def test_missing_key_is_reported(self):
        with open(SAMPLE_POLICY, "r", encoding="utf-8") as handle:
            policy = json.load(handle)
        del policy["budgets"]
        problems = validator.policy_problems(policy)
        self.assertTrue(any("budgets" in problem for problem in problems))

    def test_unknown_sensitive_pattern_is_reported(self):
        with open(SAMPLE_POLICY, "r", encoding="utf-8") as handle:
            policy = json.load(handle)
        policy["sensitive_patterns"].append("passport_number")
        problems = validator.policy_problems(policy)
        self.assertTrue(any("passport_number" in problem for problem in problems))


class ExampleAndCliTests(unittest.TestCase):
    def test_example_files_match_expected_decisions(self):
        policy = validator.load_policy(str(SAMPLE_POLICY))
        expected = {
            ACTION_GREEN: ("GREEN", 0),
            ACTION_AMBER: ("AMBER", 20),
            ACTION_RED: ("RED", 30),
        }
        for path, (decision, exit_code) in expected.items():
            with open(path, "r", encoding="utf-8") as handle:
                result = validator.evaluate(policy, json.load(handle))
            self.assertEqual(result["decision"], decision, path.name)
            self.assertEqual(result["exit_code"], exit_code, path.name)

    def test_cli_json_output_and_exit_code(self):
        proc = subprocess.run(
            [
                sys.executable,
                str(ROOT / "validator.py"),
                "--policy",
                str(SAMPLE_POLICY),
                "--action",
                str(ACTION_AMBER),
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(proc.returncode, 20, proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertEqual(payload["decision"], "AMBER")
        self.assertTrue(payload["require_approval"])
        self.assertEqual(payload["matched_rules"], ["R-02"])
        self.assertEqual(payload["exit_code"], 20)

    def test_cli_text_output_and_exit_code(self):
        proc = subprocess.run(
            [
                sys.executable,
                str(ROOT / "validator.py"),
                "--policy",
                str(SAMPLE_POLICY),
                "--action",
                str(ACTION_RED),
                "--format",
                "text",
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(proc.returncode, 30, proc.stderr)
        self.assertIn("DECISION  RED", proc.stdout)
        self.assertIn("exit 30", proc.stdout)
        self.assertIn("denied tool: db.drop", proc.stdout)

    def test_cli_reads_action_from_stdin(self):
        action = base_action()
        proc = subprocess.run(
            [
                sys.executable,
                str(ROOT / "validator.py"),
                "--policy",
                str(SAMPLE_POLICY),
                "--action",
                "-",
            ],
            input=json.dumps(action),
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["decision"], "GREEN")

    def test_cli_bad_input_returns_exit_2(self):
        proc = subprocess.run(
            [
                sys.executable,
                str(ROOT / "validator.py"),
                "--policy",
                str(SAMPLE_POLICY),
                "--action",
                str(ROOT / "examples" / "does-not-exist.json"),
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("validator error:", proc.stderr)


if __name__ == "__main__":
    unittest.main()
