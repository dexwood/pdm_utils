""" Unit tests for the AragornHandler class."""

import unittest

from pdm_utils.classes.aragornhandler import AragornHandler

# Aragorn 1.2.41 output (-gcbact -br -wa -l) for Alice tRNA 170
DETERMINATE_OUTPUT = (
    ">t170\n"
    "1 gene found\n"
    "1   tRNA-Gln                        [1,76]\t37  \t(ttg)\n"
    "tggggtatggtggcaatctggcagtcccgccggactttgactccggaggtgcaggttcgagccctgct"
    "accccatc\n"
    "(((((((ss(.((ddddddddddd)).)s(((((ccAAAcc)))))vvvv(((((ttttttt)))))"
    ")))))))\n")

# Aragorn 1.2.41 output (-gcbact -br -wa -l) for Enygma's tRNA at
# 102039..102109
INDETERMINATE_OUTPUT = (
    ">enygma\n"
    "1 gene found\n"
    "1   tRNA-?(Ala|Gly)                 [1,71]\t34  \t(gc) \n"
    "tgtcacgtagcttaattggcaaagcaatcctaggccaaggatgatgttggttcgaatccaactgtgac"
    "agc\n"
    "(((((((ss((((dddddddd))))s(((((ccAAcc)))))vvv(((((ttttttt)))))))))))"
    ")\n")


class TestAragornHandler(unittest.TestCase):

    def test_parse_trnas_1(self):
        """Verify a determinate tRNA keeps its full structure."""
        handler = AragornHandler("t170", "")
        handler.out_str = DETERMINATE_OUTPUT
        handler.parse_trnas()
        with self.subTest():
            self.assertEqual(handler.trna_tally, 1)
        with self.subTest():
            self.assertEqual(handler.trnas[0]["AminoAcid"], "Gln")
        with self.subTest():
            self.assertEqual(
                handler.trnas[0]["Structure"],
                "(((((((..(.((...........)).).(((((.......)))))....(((((......"
                ".))))))))))))..")

    def test_parse_trnas_2(self):
        """Verify an indeterminate tRNA keeps its full structure."""
        handler = AragornHandler("enygma", "")
        handler.out_str = INDETERMINATE_OUTPUT
        handler.parse_trnas()
        with self.subTest():
            self.assertEqual(handler.trna_tally, 1)
        with self.subTest():
            self.assertEqual(handler.trnas[0]["AminoAcid"], "Ala|Gly")
        with self.subTest():
            self.assertEqual(
                handler.trnas[0]["Structure"],
                "(((((((..((((........)))).(((((......)))))...(((((.......)))"
                ")))))))))..")


if __name__ == '__main__':
    unittest.main()
