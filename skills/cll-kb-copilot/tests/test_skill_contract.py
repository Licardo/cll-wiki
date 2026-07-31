from __future__ import annotations

import unittest
from pathlib import Path


SKILL_ROOT = Path(__file__).resolve().parents[1]


class SkillInteractionContractTests(unittest.TestCase):
    def test_bare_invocation_has_deterministic_capability_overview(self) -> None:
        skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
        contract = (
            SKILL_ROOT / "references" / "interaction-contracts.md"
        ).read_text(encoding="utf-8")

        self.assertIn("capability_overview", skill)
        self.assertIn("no substantive request", skill)
        self.assertIn("Do not search or open the knowledge base", skill)
        self.assertIn("Do not read personal data", skill)
        self.assertIn("Do not write any state", skill)
        self.assertIn("Capability overview", contract)

        for capability in (
            "CLL基础知识",
            "个人情况与复诊准备",
            "个人病例与原始报告",
            "医生参考",
            "证据追溯",
            "最新信息核验",
            "知识库维护",
        ):
            self.assertIn(capability, contract)

        self.assertGreaterEqual(contract.count("示例："), 7)


if __name__ == "__main__":
    unittest.main()
