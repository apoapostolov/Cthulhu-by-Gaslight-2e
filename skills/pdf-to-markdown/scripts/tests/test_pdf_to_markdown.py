from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import ocr_markdown_audit as audit  # noqa: E402
import pdf_to_markdown as ptm  # noqa: E402


class PdfToMarkdownTests(unittest.TestCase):
    def test_parse_mapping_flag_parses_pairs(self) -> None:
        result = ptm.parse_mapping_flag(["old=new", "foo = bar"])
        self.assertEqual(result, {"old": "new", "foo": "bar"})

    def test_parse_mapping_flag_rejects_invalid_input(self) -> None:
        with self.assertRaises(ValueError):
            ptm.parse_mapping_flag(["missing-equals"])

    def test_repair_flattened_tables_text_rebuilds_row_line(self) -> None:
        sample = "D66 WEALTH GEAR 11-16 Too much debt. -2 21-26 In debt. -1\n"

        fixed, changed = ptm.repair_flattened_tables_text(sample)

        self.assertEqual(changed, 1)
        self.assertEqual(
            fixed,
            "| D66 | WEALTH GEAR |\n| --- | --- |\n| 11-16 | Too much debt. -2 |\n| 21-26 | In debt. -1 |\n",
        )

    def test_build_pipeline_passes_stays_generic(self) -> None:
        names = [name for name, _ in ptm.build_pipeline_passes(ptm.DOCUMENT_PROFILES["default"])]

        self.assertIn("flattened-tables", names)
        self.assertIn("table-footnotes", names)
        self.assertIn("weapon-type-glyphs", names)
        self.assertIn("dropcap-repair", names)
        self.assertNotIn("forbidden-lands", names)

    def test_run_passes_can_select_a_single_pass(self) -> None:
        calls: list[str] = []

        def first(lines: list[str]) -> list[str]:
            calls.append("first")
            return [*lines, "first\n"]

        def second(lines: list[str]) -> list[str]:
            calls.append("second")
            return [*lines, "second\n"]

        result = ptm.run_passes(
            ["start\n"],
            [("first", first), ("second", second)],
            selected_passes=["second"],
        )

        self.assertEqual(calls, ["second"])
        self.assertEqual(result, ["start\n", "second\n"])

    def test_run_passes_can_skip_a_pass(self) -> None:
        calls: list[str] = []

        def first(lines: list[str]) -> list[str]:
            calls.append("first")
            return [*lines, "first\n"]

        def second(lines: list[str]) -> list[str]:
            calls.append("second")
            return [*lines, "second\n"]

        result = ptm.run_passes(
            ["start\n"],
            [("first", first), ("second", second)],
            skip_passes=["first"],
        )

        self.assertEqual(calls, ["second"])
        self.assertEqual(result, ["start\n", "second\n"])

    def test_paragraph_joining_preserves_table_like_blocks(self) -> None:
        sample = [
            "D6 Spirit Animals Personality Type +20% Modifier to the…\n",
            "1 Bear, bull, eagle Mighty: Your hero attempts to solve problems first by means of physical force and brawn.\n",
            "2 Beaver, gyrfalcon, seal Steadfast: Your hero believes that technique, craft, and expertise are the secrets of success.\n",
            "\n",
            "This is a normal paragraph\n",
            "that should still join.\n",
        ]

        result = ptm.pass7_paragraph_joining(sample)

        self.assertEqual(result[:3], sample[:3])
        self.assertEqual(result[3], "\n")
        self.assertEqual(result[4], "This is a normal paragraph that should still join.\n")

    def test_table_asterisk_footnotes_normalize_with_custom_glyph(self) -> None:
        sample = [
            "| Baldur | Light, Happiness, Peace |\n",
            "| Hel\\* | Death, Decay, Poison |\n",
            "| Loki\\* | Deception, Dishonor, Trickery |\n",
            "\n",
            "\\* The open worship of Hel and Loki is very rare and seen by society at large as a serious character flaw.\n",
        ]

        result = ptm.pass8b_table_asterisk_footnotes(sample, glyphs={1: "‡"})

        self.assertEqual(result[1], "| Hel‡ | Death, Decay, Poison |\n")
        self.assertEqual(result[2], "| Loki‡ | Deception, Dishonor, Trickery |\n")
        self.assertEqual(result[3], "‡ The open worship of Hel and Loki is very rare and seen by society at large as a serious character flaw.\n")
        self.assertNotIn("\n\n‡ The open worship of Hel and Loki is very rare and seen by society at large as a serious character flaw.\n", "".join(result))

    def test_table_asterisk_footnotes_support_multiple_glyph_levels(self) -> None:
        sample = [
            "| One | First |\n",
            "| Two | Second |\n",
            "| Three | Third |\n",
            "| Four | Fourth |\n",
            "\n",
            "* First note text.\n",
            "** Second note text.\n",
            "*** Third note text.\n",
            "**** Fourth note text.\n",
        ]

        result = ptm.pass8b_table_asterisk_footnotes(
            sample,
            glyphs={1: "†", 2: "‡", 3: "§", 4: "¶"},
        )

        self.assertEqual(result[4], "† First note text.\n")
        self.assertEqual(result[5], "‡ Second note text.\n")
        self.assertEqual(result[6], "§ Third note text.\n")
        self.assertEqual(result[7], "¶ Fourth note text.\n")
        self.assertNotIn("\n\n† First note text.\n", "".join(result))
        self.assertNotIn("\n\n‡ Second note text.\n", "".join(result))

    def test_table_asterisk_footnotes_convert_bullet_footers(self) -> None:
        sample = [
            "| Metric | Imperial | Approximate |\n",
            "| --- | --- | --- |\n",
            "| 100 km | 62 miles | 15 hours of walking* |\n",
            "| 10 km | 6 miles | 2 hours of walking* |\n",
            "\n",
            "- At a normal human walking speed (MOV 8).\n",
            "\n",
            "Next paragraph starts here.\n",
        ]

        result = ptm.pass8b_table_asterisk_footnotes(sample, glyphs={1: "†"})

        self.assertEqual(result[2], "| 100 km | 62 miles | 15 hours of walking† |\n")
        self.assertEqual(result[3], "| 10 km | 6 miles | 2 hours of walking† |\n")
        self.assertEqual(result[4], "† At a normal human walking speed (MOV 8).\n")
        self.assertEqual(result[5], "\n")
        self.assertEqual(result[6], "Next paragraph starts here.\n")

    def test_table_asterisk_footnotes_convert_italic_footers(self) -> None:
        sample = [
            "| Cargo | 100 kilos* | 4 tons* | ½ ton* | 7 tons* |\n",
            "| Skill | Boat | Boat | Boat | Shiphandling |\n",
            "\n",
            "*Assuming no passengers. Reduce cargo capacity by a fraction for each passenger.\n",
            "\n",
            "Next paragraph starts here.\n",
        ]

        result = ptm.pass8b_table_asterisk_footnotes(sample, glyphs={1: "†"})

        self.assertEqual(result[0], "| Cargo | 100 kilos† | 4 tons† | ½ ton† | 7 tons† |\n")
        self.assertEqual(
            result[2],
            "† Assuming no passengers. Reduce cargo capacity by a fraction for each passenger.\n",
        )
        self.assertEqual(result[3], "\n")
        self.assertEqual(result[4], "Next paragraph starts here.\n")

    def test_weapon_type_glyphs_normalize_tables_and_legends(self) -> None:
        sample = [
            "| Category | Name | Type |\n",
            "| --- | --- | --- |\n",
            "| Sword | Broadsword | S |\n",
            "| Spear | Long Spear | I |\n",
            "\n",
            "- **Crushing (C):** Weapons with blunt edges used for crushing.\n",
            "- **Cut-and-thrust (CT):** Weapons capable of slashing or thrusting.\n",
        ]

        result = ptm.pass8c_weapon_type_glyphs(sample)

        self.assertEqual(result[2], "| Sword | Broadsword | 🪓 |\n")
        self.assertEqual(result[3], "| Spear | Long Spear | 🗡 |\n")
        self.assertEqual(result[5], "- **Crushing (🔨):** Weapons with blunt edges used for crushing.\n")
        self.assertEqual(result[6], "- **Cut-and-thrust (⚔):** Weapons capable of slashing or thrusting.\n")

    def test_table_effect_prefixes_are_bolded(self) -> None:
        sample = [
            "| D100 | Effect |\n",
            "|---|---|\n",
            "| 75–78 | Attack: Weapon used in attack dropped. Parry: Parrying weapon dropped. |\n",
            "| 99 | Spectacular Failure: Roll twice on this table. |\n",
        ]

        result = ptm.pass8d_table_effect_prefixes(sample)

        self.assertEqual(
            result[2],
            "| 75–78 | **Attack:** Weapon used in attack dropped. **Parry:** Parrying weapon dropped. |\n",
        )
        self.assertEqual(result[3], "| 99 | **Spectacular Failure:** Roll twice on this table. |\n")

    def test_audit_detects_table_footnote_candidates(self) -> None:
        sample = (
            "| Hel\\* | Death, Decay, Poison |\n"
            "| Loki\\* | Deception, Dishonor, Trickery |\n"
            "\n"
            "\\* The open worship of Hel and Loki is very rare and seen by society at large as a serious character flaw.\n"
        )

        candidates = audit.table_footnote_candidates(sample)

        self.assertEqual(
            candidates,
            [
                (
                    r"\* The open worship of Hel and Loki is very rare and seen by society at large as a serious character flaw.",
                    1,
                )
            ],
        )

    def test_audit_detects_short_multi_asterisk_footnotes(self) -> None:
        sample = (
            "| One | First |\n"
            "| Two | Second |\n"
            "\n"
            "** Second note text.\n"
        )

        candidates = audit.table_footnote_candidates(sample)

        self.assertEqual(candidates, [("** Second note text.", 1)])

    def test_audit_detects_table_footer_bullet_notes(self) -> None:
        sample = (
            "| Metric | Imperial | Approximate |\n"
            "| --- | --- | --- |\n"
            "| 100 km | 62 miles | 15 hours of walking* |\n"
            "| 10 km | 6 miles | 2 hours of walking* |\n"
            "\n"
            "- At a normal human walking speed (MOV 8).\n"
        )

        candidates = audit.table_footnote_candidates(sample)

        self.assertEqual(candidates, [("- At a normal human walking speed (MOV 8).", 1)])

    def test_loose_lists_preserves_spacing_for_long_bullets(self) -> None:
        sample = [
            "- Short bullet one.\n",
            "\n",
            "- Short bullet two.\n",
            "\n",
            "- **Long Entry:** This bullet is deliberately long enough to keep\n",
            "  its own spacing.\n",
            "\n",
            "- **Another Long Entry:** This one should keep spacing too.\n",
        ]

        result = ptm.pass10_loose_lists(sample)

        self.assertEqual(result[0], "- Short bullet one.\n")
        self.assertEqual(result[1], "- Short bullet two.\n")
        self.assertEqual(result[2], "\n")
        self.assertEqual(result[3], "- **Long Entry:** This bullet is deliberately long enough to keep\n")
        self.assertEqual(result[4], "  its own spacing.\n")
        self.assertEqual(result[5], "\n")
        self.assertEqual(result[6], "- **Another Long Entry:** This one should keep spacing too.\n")

    def test_audit_detects_italic_table_footnote_candidates(self) -> None:
        sample = (
            "| Cargo | 100 kilos* | 4 tons* | ½ ton* | 7 tons* |\n"
            "| Skill | Boat | Boat | Boat | Shiphandling |\n"
            "\n"
            "*Assuming no passengers. Reduce cargo capacity by a fraction for each passenger.\n"
        )

        candidates = audit.table_footnote_candidates(sample)

        self.assertEqual(
            candidates,
            [
                (
                    "*Assuming no passengers. Reduce cargo capacity by a fraction for each passenger.",
                    1,
                )
            ],
        )

    def test_audit_detects_collapsed_heading_candidates(self) -> None:
        sample = (
            "Real Time **Real time** is when the same amount of time passes for the players and gamemaster as it does for your heroes.\n"
        )

        candidates = audit.collapsed_heading_candidates(sample)

        self.assertEqual(
            candidates,
            [
                (
                    "Real Time **Real time** is when the same amount of time passes for the players and gamemaster as it does for your heroes.",
                    1,
                )
            ],
        )

    def test_audit_ignores_regular_prose_with_bold_terms(self) -> None:
        samples = [
            "A **Ship Record Sheet** has been provided on page 139 for hero- and nonplayer character-owned ships, and should be filled out in as much detail as desired.\n",
            "In **Phase 3: The Return** the heroes decide to spend their 1 preparation point.\n",
            "**Table: Weapons and Armor**\n",
        ]

        for sample in samples:
            self.assertEqual(audit.collapsed_heading_candidates(sample), [])

    def test_collect_artifact_counts_include_collapsed_heading_candidates(self) -> None:
        sample = "Real Time **Real time** is when the same amount of time passes for the players and gamemaster as it does for your heroes.\n"

        counts = ptm.collect_artifact_counts(sample)

        self.assertGreaterEqual(counts["collapsed_heading_candidates"], 1)

    def test_cli_version_reports_script_version(self) -> None:
        completed = subprocess.run(
            [sys.executable, str(SCRIPTS / "pdf_to_markdown.py"), "--version"],
            check=True,
            capture_output=True,
            text=True,
        )

        self.assertEqual(completed.stdout.strip(), ptm.__version__)

    def test_cli_list_passes_prints_expected_pass(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            pdf_path = Path(tmpdir) / "sample.pdf"
            out_dir = Path(tmpdir) / "out"
            pdf_path.write_text("", encoding="utf-8")

            completed = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS / "pdf_to_markdown.py"),
                    "--list-passes",
                    str(pdf_path),
                    str(out_dir),
                ],
                check=True,
                capture_output=True,
                text=True,
            )

        passes = completed.stdout.splitlines()
        self.assertIn("flattened-tables", passes)
        self.assertIn("table-footnotes", passes)
        self.assertIn("dropcap-repair", passes)


if __name__ == "__main__":
    unittest.main()
