"""Unit tests for DeepTMHMM helper functions."""

import importlib.util
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock, patch

MODULE_PATH = Path(__file__).resolve().parents[2].joinpath(
    "src", "pdm_utils", "functions", "deeptmhmm.py"
)
SPEC = importlib.util.spec_from_file_location("pdm_utils.functions.deeptmhmm",
                                              MODULE_PATH)
deeptmhmm = importlib.util.module_from_spec(SPEC)
sys.modules.setdefault("biolib", types.SimpleNamespace(load=Mock()))
SPEC.loader.exec_module(deeptmhmm)


THREELINE_DATA = ">seq1 | TM\nAAAA\nSSMM\n"


class TestDeepTMHMM(unittest.TestCase):

    def test_run_deeptmhmm_local_command_1(self):
        """Verify local command override is used and parsed."""
        with tempfile.TemporaryDirectory() as tmpdir:
            temp_path = Path(tmpdir)
            infile = temp_path.joinpath("batch_1.fasta")
            infile.write_text(">seq1\nAAAA\n")

            writer = temp_path.joinpath("write_output.py")
            writer.write_text(
                "from pathlib import Path\n"
                "import sys\n"
                "output_dir = Path(sys.argv[2])\n"
                "if output_dir.exists():\n"
                "    raise SystemExit('output already exists')\n"
                "output_dir.mkdir(parents=True)\n"
                "output_dir.joinpath('predicted_topologies.3line').write_text("
                "'>seq1 | TM\\nAAAA\\nSSMM\\n')\n"
            )

            command = f"{sys.executable} {writer} {{input}} {{output_dir}}"
            expected = {"AAAA": [("signal", (1, 2)),
                                  ("transmembrane", (3, 4))]}

            with patch.dict(os.environ, {deeptmhmm.LOCAL_CMD: command},
                            clear=False):
                with patch.object(deeptmhmm, "load_api") as api:
                    result = deeptmhmm.run_deeptmhmm(infile, machine="local")

            self.assertEqual(result, expected)
            api.assert_not_called()

    def test_run_deeptmhmm_local_command_2(self):
        """Verify missing placeholders are rejected."""
        with tempfile.TemporaryDirectory() as tmpdir:
            infile = Path(tmpdir).joinpath("batch_1.fasta")
            infile.write_text(">seq1\nAAAA\n")

            command = f"{sys.executable} -c pass {{input}}"

            with patch.dict(os.environ, {deeptmhmm.LOCAL_CMD: command},
                            clear=False):
                with self.assertRaises(deeptmhmm.DeepTMHMMError) as err:
                    deeptmhmm.run_deeptmhmm(infile, machine="local")

        self.assertIn("output_dir", str(err.exception))

    def test_run_deeptmhmm_local_command_3(self):
        """Verify missing output file is rejected."""
        with tempfile.TemporaryDirectory() as tmpdir:
            temp_path = Path(tmpdir)
            infile = temp_path.joinpath("batch_1.fasta")
            infile.write_text(">seq1\nAAAA\n")

            writer = temp_path.joinpath("no_output.py")
            writer.write_text("import sys\n")

            command = f"{sys.executable} {writer} {{input}} {{output_dir}}"

            with patch.dict(os.environ, {deeptmhmm.LOCAL_CMD: command},
                            clear=False):
                with self.assertRaises(deeptmhmm.DeepTMHMMError) as err:
                    deeptmhmm.run_deeptmhmm(infile, machine="local")

        self.assertIn("predicted_topologies.3line", str(err.exception))

    def test_run_deeptmhmm_local_1(self):
        """Verify local BioLib fallback remains unchanged."""
        mock_api = Mock()
        mock_job = Mock()
        mock_outfile = Mock()
        mock_outfile.get_data.return_value = THREELINE_DATA
        mock_job.get_output_file.return_value = mock_outfile
        mock_api.cli.return_value = mock_job

        with tempfile.TemporaryDirectory() as tmpdir:
            infile = Path(tmpdir).joinpath("batch_1.fasta")
            infile.write_text(">seq1\nAAAA\n")

            with patch.dict(os.environ, {}, clear=True):
                with patch.object(deeptmhmm, "load_api", return_value=mock_api):
                    result = deeptmhmm.run_deeptmhmm(infile, machine="local")

        expected = {"AAAA": [("signal", (1, 2)),
                              ("transmembrane", (3, 4))]}
        self.assertEqual(result, expected)
        mock_api.cli.assert_called_with(args=f"--fasta {infile}",
                                        machine="local")

    def test_run_deeptmhmm_local_command_spaces_1(self):
        """Verify a FASTA path with spaces stays a single argument."""
        with tempfile.TemporaryDirectory() as tmpdir:
            temp_path = Path(tmpdir)
            space_dir = temp_path.joinpath("with space")
            space_dir.mkdir()
            infile = space_dir.joinpath("batch_1.fasta")
            infile.write_text(">seq1\nAAAA\n")

            writer = temp_path.joinpath("write_output.py")
            writer.write_text(
                "from pathlib import Path\n"
                "import sys\n"
                "output_dir = Path(sys.argv[2])\n"
                "output_dir.mkdir(parents=True, exist_ok=True)\n"
                "output_dir.joinpath('predicted_topologies.3line').write_text("
                "'>seq1 | TM\\nAAAA\\nSSMM\\n')\n"
            )

            command = f"{sys.executable} {writer} {{input}} {{output_dir}}"
            expected = {"AAAA": [("signal", (1, 2)),
                                  ("transmembrane", (3, 4))]}

            with patch.dict(os.environ, {deeptmhmm.LOCAL_CMD: command},
                            clear=False):
                with patch.object(deeptmhmm, "load_api") as api:
                    result = deeptmhmm.run_deeptmhmm(infile, machine="local")

            self.assertEqual(result, expected)
            api.assert_not_called()

    def test_validate_local_command_template_allows_literal_braces(self):
        """Verify literal shell braces are not treated as placeholders."""
        template = ("predict --fasta {input} --out {output_dir} "
                    "| awk '{print $2}'")
        # Should not raise.
        deeptmhmm.validate_local_command_template(template)

    def test_validate_local_command_template_rejects_unknown(self):
        """Verify an unknown {placeholder} is rejected."""
        template = "predict {input} {output_dir} {bogus}"
        with self.assertRaises(deeptmhmm.DeepTMHMMError) as err:
            deeptmhmm.validate_local_command_template(template)
        self.assertIn("bogus", str(err.exception))

    def test_parse_3line_malformed_raises(self):
        """Verify malformed 3line output raises DeepTMHMMError."""
        with self.assertRaises(deeptmhmm.DeepTMHMMError):
            deeptmhmm.parse_3line(">seq1\nAAAA\n")


if __name__ == "__main__":
    unittest.main()
