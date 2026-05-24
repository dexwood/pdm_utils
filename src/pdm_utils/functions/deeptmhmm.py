"""Functions for running DeepTMHMM and parsing the output."""

import functools
import os
import re
import shlex
from operator import itemgetter
from itertools import groupby
import subprocess

import biolib

LOCAL_CMD = "DEEPTMHMM_CMD"
THREELINE = "predicted_topologies.3line"


class DeepTMHMMError(Exception):
    """Raised when a DeepTMHMM invocation cannot be completed."""


@functools.lru_cache(maxsize=None)
def load_api():
    """Load the BioLib DeepTMHMM API lazily."""
    return biolib.load("DTU/DeepTMHMM")


def get_local_command_template():
    """Return the configured local DeepTMHMM command template, if any."""
    return os.environ.get(LOCAL_CMD)


def build_local_output_dir(infile):
    """Return a deterministic output dir for a local DeepTMHMM batch."""
    return infile.parent.joinpath(f"{infile.stem}_deeptmhmm")


def validate_local_command_template(command_template):
    """Validate placeholders accepted by the local command template.

    Only simple ``{name}`` tokens are treated as placeholders, so literal
    braces in the command (e.g. an ``awk '{print $2}'`` clause) are left
    untouched rather than rejected.
    """
    placeholders = set(re.findall(r"\{([A-Za-z_][A-Za-z0-9_]*)\}",
                                  command_template))

    required = {"input", "output_dir"}
    missing = required.difference(placeholders)
    if missing:
        missing_text = ", ".join(sorted(missing))
        raise DeepTMHMMError(
            f"{LOCAL_CMD} is missing required placeholder(s): {missing_text}"
        )

    unknown = placeholders.difference(required)
    if unknown:
        unknown_text = ", ".join(sorted(unknown))
        raise DeepTMHMMError(
            f"{LOCAL_CMD} contains unsupported placeholder(s): {unknown_text}"
        )


def prepare_local_output_dir(output_dir):
    """Ensure a writable output directory, clearing only stale results.

    Removes a previous ``predicted_topologies.3line`` so a stale file is not
    mistaken for fresh output, but never deletes other directory contents.
    """
    if output_dir.exists() and not output_dir.is_dir():
        raise DeepTMHMMError(
            f"unable to create local DeepTMHMM output directory: "
            f"'{output_dir}' exists and is not a directory"
        )

    output_dir.mkdir(parents=True, exist_ok=True)

    stale_output = output_dir.joinpath(THREELINE)
    if stale_output.exists():
        stale_output.unlink()


def run_local_command(infile):
    """Run a user-provided local DeepTMHMM command template."""
    command_template = get_local_command_template()
    validate_local_command_template(command_template)

    infile = infile.resolve()
    output_dir = build_local_output_dir(infile).resolve()
    prepare_local_output_dir(output_dir)

    try:
        tokens = shlex.split(command_template)
    except ValueError as err:
        raise DeepTMHMMError(
            f"unable to parse {LOCAL_CMD}: {err}"
        ) from err

    # Substitute per token so paths containing spaces remain single arguments.
    substitutions = {"{input}": str(infile), "{output_dir}": str(output_dir)}
    command = []
    for token in tokens:
        for placeholder, value in substitutions.items():
            token = token.replace(placeholder, value)
        command.append(token)

    try:
        result = subprocess.run(command, capture_output=True,
                                text=True, check=False)
    except OSError as err:
        raise DeepTMHMMError(
            f"unable to execute {LOCAL_CMD}: {err}"
        ) from err

    if result.returncode != 0:
        message = result.stderr.strip() or result.stdout.strip()
        if message == "":
            message = f"command exited with status {result.returncode}"
        raise DeepTMHMMError(
            f"local DeepTMHMM command failed: {message}"
        )

    output_file = output_dir.joinpath(THREELINE)
    if not output_file.is_file():
        raise DeepTMHMMError(
            f"local DeepTMHMM command did not create "
            f"'{output_file}'"
        )

    return output_file.read_text()


def run_deeptmhmm(infile, machine="local"):
    """Execute a DeepTMHMM job using the input file, and return
    the coordinates of predicted signal or transmembrane domains.

    :param infile: the path to a local FASTA protein sequence file
    :type infile: pathlib.Path
    :
    :return: pred_dict
    """
    if machine == "local":
        command_template = get_local_command_template()
        if command_template:
            return parse_3line(run_local_command(infile))

        job = load_api().cli(args=f"--fasta {infile}", machine=machine)
    elif machine == "remote":
        job = load_api().cli(args=f"--fasta {infile}")
    else:
        raise ValueError(
                    "DeepTMHMM run machine must either be remote or local.")

    outfile = job.get_output_file(f"/{THREELINE}")

    return parse_3line(outfile.get_data())


def parse_3line(data):
    """Parse each translation's topology from a 3line FASTA-like file
    returned by DeepTMHMM.

    :param data: raw contents of the 3line file returned by DeepTMHMM
    :type data: str or bytes
    :return: domains
    """
    if isinstance(data, str):
        pass
    elif isinstance(data, bytes):
        data = data.decode("utf-8")     # decode bytes as utf-8 strings
    else:
        raise TypeError(f"unsupported type: {type(data)}; data should be a "
                        f"bytes or str object")

    data = data.split("\n>")                        # separate FASTA entries
    data = [x.rstrip().split("\n") for x in data]   # split to 3lines per entry

    # Add type hint for domains dictionary
    domains: dict[str, list[tuple[str, tuple[int, int]]]] = dict()
    for entry in data:
        if len(entry) != 3:
            raise DeepTMHMMError(
                "malformed DeepTMHMM 3line output: expected 3 lines per "
                f"entry, got {len(entry)}"
            )
        _, translation, topology = entry
        # Track indices of the signal/membrane-predicted states
        temp_dict = {"S": [], "M": []}
        for i, state in enumerate(topology):
            if state in ("S", "M"):
                temp_dict[state].append(i+1)

        # Interpret the tracked indices to continuous ranges
        domains[translation] = list()
        for r in find_continuous_ranges(temp_dict["S"]):
            domains[translation].append(("signal", r))
        for r in find_continuous_ranges(temp_dict["M"]):
            domains[translation].append(("transmembrane", r))

    return domains


def find_continuous_ranges(data):
    """Identify and return continuous integer ranges in the input data.

    :param data: the input data to scan for continuous ranges
    :type data: list[int]
    """
    # Adapted with little modification from
    # https://stackoverflow.com/questions/2154249
    for k, g in groupby(enumerate(data), lambda x: x[0] - x[1]):
        group = (map(itemgetter(1), g))
        group = list(map(int, group))
        yield group[0], group[-1]
