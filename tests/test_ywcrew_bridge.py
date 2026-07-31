from __future__ import annotations

import importlib.util
import os
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BRIDGE_PATH = ROOT / "scripts" / "ywcrew_bridge.py"
SPEC = importlib.util.spec_from_file_location(
    "route_ai_tasks_ywcrew_bridge",
    BRIDGE_PATH,
)
if SPEC is None or SPEC.loader is None:  # pragma: no cover - import guard
    raise RuntimeError(f"cannot import {BRIDGE_PATH}")
bridge = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bridge)


class YwcrewBridgeTests(unittest.TestCase):
    def test_antigravity_route_maps_to_agy_without_losing_exact_model(self) -> None:
        backends = [
            {
                "backend": "agy",
                "enabled": True,
                "auth": "ok",
                "supportsEffort": True,
                "models": [
                    {
                        "id": "gemini-3.6-flash",
                        "efforts": ["low", "medium", "high"],
                    }
                ],
            }
        ]

        route = bridge.validate_backend_route(
            backends,
            provider="antigravity",
            model="gemini-3.6-flash-medium",
            effort="medium",
        )

        self.assertEqual("antigravity", route["provider"])
        self.assertEqual("agy", route["backend"])
        self.assertEqual("gemini-3.6-flash-medium", route["model"])
        self.assertIsNone(route["effort"])
        self.assertEqual("medium", route["effectiveEffort"])
        self.assertEqual([], route["warnings"])

    def test_task_spec_and_submit_command_keep_payload_off_argv(self) -> None:
        prompt = "Review the selected implementation and report concrete evidence."
        with tempfile.TemporaryDirectory(prefix="route-ai-bridge-") as cwd:
            spec = bridge.build_task_spec(
                provider="kimi",
                model="kimi-code/k3-256k",
                effort="high",
                prompt=prompt,
                cwd=cwd,
                files=("src/**/*.py", "!src/generated/**"),
                mode="read-only",
                strict=True,
            )

        self.assertEqual("kimi", spec["backend"])
        self.assertEqual("kimi-code/k3-256k", spec["model"])
        self.assertEqual("high", spec["effort"])
        self.assertEqual(prompt, spec["task"]["objective"])
        self.assertTrue(spec["strict"])

        executable = (
            r"C:\trusted\ywcrew.exe"
            if os.name == "nt"
            else "/opt/trusted/ywcrew"
        )
        command = bridge.build_submit_command(executable)
        self.assertEqual([executable, "run", "--stdin"], command)
        self.assertNotIn(prompt, command)

    def test_bridge_rejects_escaping_file_globs_and_relative_executable(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory(prefix="route-ai-bridge-") as cwd:
            with self.assertRaisesRegex(ValueError, "escape cwd"):
                bridge.build_task_spec(
                    provider="grok",
                    model="grok-4.5",
                    effort="medium",
                    prompt="Review this implementation using only the supplied files.",
                    cwd=cwd,
                    files=("../secret.txt",),
                    strict=True,
                )

        with self.assertRaisesRegex(ValueError, "absolute path"):
            bridge.build_submit_command("ywcrew")


if __name__ == "__main__":
    unittest.main()
