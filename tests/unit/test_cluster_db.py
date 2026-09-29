import csv
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

HAS_PHAMCLUST = importlib.util.find_spec("phamclust") is not None

if HAS_PHAMCLUST:
    from pdm_utils.pipelines import cluster_db


def write_similarity_matrix(filepath, genomes):
    rows = [str(len(genomes))]
    for i, genome in enumerate(genomes):
        weights = ["1.0" if i == j else "0.5" for j in range(len(genomes))]
        rows.append("\t".join([genome, *weights]))
    filepath.parent.mkdir(parents=True, exist_ok=True)
    filepath.write_text("\n".join(rows) + "\n")


def write_genomes(genomes_dir, genomes):
    genomes_dir.mkdir(parents=True)
    for genome in genomes:
        genomes_dir.joinpath(f"{genome}.faa").write_text(f">{genome}\nM\n")


def write_phamclust_output(output_dir):
    """Lay out output the way phamclust 1.3 writes it: cluster and
    singleton directories directly in the output directory, beside its
    log and pairwise matrices."""
    output_dir.joinpath("phamclust.log").write_text("")
    write_similarity_matrix(
        output_dir.joinpath("pairwise_peq_similarities.tsv"),
        ["Alpha", "Beta", "Gamma", "Delta", "Echo", "Fox", "Golf"])

    cluster_1 = output_dir.joinpath("cluster_1")
    write_similarity_matrix(cluster_1.joinpath("peq_similarity.tsv"),
                            ["Alpha", "Beta", "Gamma", "Delta"])
    write_similarity_matrix(cluster_1.joinpath("subcluster_1_similarity.tsv"),
                            ["Alpha", "Beta"])
    write_similarity_matrix(cluster_1.joinpath("subcluster_2_similarity.tsv"),
                            ["Gamma", "Delta"])
    write_genomes(cluster_1.joinpath("genomes"),
                  ["Alpha", "Beta", "Gamma", "Delta"])

    cluster_2 = output_dir.joinpath("cluster_2")
    write_similarity_matrix(cluster_2.joinpath("peq_similarity.tsv"),
                            ["Echo", "Fox"])
    write_genomes(cluster_2.joinpath("genomes"), ["Echo", "Fox"])

    write_genomes(output_dir.joinpath("singletons", "genomes"), ["Golf"])


@unittest.skipUnless(HAS_PHAMCLUST, "phamclust is not installed")
class TestParsePhamclustClusterSchema(unittest.TestCase):
    def test_parses_clusters_written_directly_into_output_dir(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            output_dir = Path(temp_dir)
            write_phamclust_output(output_dir)

            cluster_schema, subcluster_schema = \
                cluster_db.parse_phamclust_cluster_schema(output_dir)

        self.assertEqual(cluster_schema.keys(), {1, 2, None})
        self.assertCountEqual(cluster_schema[1],
                              ["Alpha", "Beta", "Gamma", "Delta"])
        self.assertCountEqual(cluster_schema[2], ["Echo", "Fox"])
        self.assertEqual(cluster_schema[None], ["Golf"])
        self.assertEqual(subcluster_schema.keys(), {1, 2})
        self.assertEqual(subcluster_schema[1].keys(), {1, 2})
        self.assertCountEqual(subcluster_schema[1][1], ["Alpha", "Beta"])
        self.assertCountEqual(subcluster_schema[1][2], ["Gamma", "Delta"])
        self.assertEqual(subcluster_schema[2], {})


@unittest.skipUnless(HAS_PHAMCLUST, "phamclust is not installed")
class TestExecuteClusterDb(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

        # Fox is currently in cluster A but phamclust groups it with Echo
        old_clusters = {"Alpha": "A", "Beta": "A", "Gamma": "A",
                        "Delta": "A", "Echo": "B", "Fox": "A", "Golf": None}
        self.db_filter = Mock()
        self.db_filter.build_values.return_value = list(old_clusters)
        self.db_filter.retrieve.return_value = {
            phage: {"Cluster": [cluster], "Subcluster": [None]}
            for phage, cluster in old_clusters.items()}
        self.db_filter.group.return_value = {
            "A": ["Alpha", "Beta", "Gamma", "Delta", "Fox"],
            "B": ["Echo"], None: ["Golf"]}

        patches = [
            patch.object(cluster_db, "TEMP_DIR", str(self.root / "temp")),
            patch.object(cluster_db.pipelines_basic, "build_filter",
                         return_value=self.db_filter),
            patch.object(cluster_db, "dump_genes_and_translations"),
        ]
        for patcher in patches:
            patcher.start()
            self.addCleanup(patcher.stop)

    def tearDown(self):
        self.temp_dir.cleanup()

    def run_pipeline(self):
        cluster_db.execute_cluster_db(Mock(), folder_path=self.root,
                                      folder_name="cluster_db")
        return self.root / "cluster_db"

    def test_reads_phamclust_output_from_export_dir(self):
        with patch.object(cluster_db, "phamclust",
                          side_effect=lambda _input, output_dir, **_:
                          write_phamclust_output(output_dir)):
            export_path = self.run_pipeline()

        with export_path.joinpath("updates.csv").open(newline="") as handle:
            updates = list(csv.DictReader(handle))
        self.assertEqual(updates, [{
            "table": "phage", "field": "Cluster", "value": "B",
            "key_name": "PhageID", "key_value": "Fox"}])

    def test_exits_when_phamclust_writes_no_clusters(self):
        with patch.object(cluster_db, "phamclust"):
            with self.assertRaises(SystemExit):
                self.run_pipeline()


if __name__ == "__main__":
    unittest.main()
