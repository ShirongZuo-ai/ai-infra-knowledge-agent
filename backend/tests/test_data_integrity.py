import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from backend.services.graph_loader import load_graph


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class DataIntegrityTest(unittest.TestCase):
    def setUp(self) -> None:
        self.graph = load_graph()

    def test_node_edge_evidence_and_assessment_ids_are_unique(self) -> None:
        for key in ["nodes", "edges", "evidence", "assessments"]:
            ids = [item["id"] for item in self.graph[key]]
            self.assertEqual(len(ids), len(set(ids)), key)

    def test_edge_source_and_target_exist(self) -> None:
        node_ids = {item["id"] for item in self.graph["nodes"]}
        missing = [
            edge["id"] for edge in self.graph["edges"]
            if edge["source"] not in node_ids or edge["target"] not in node_ids
        ]
        self.assertEqual(missing, [])

    def test_evidence_references_exist(self) -> None:
        evidence_ids = {item["id"] for item in self.graph["evidence"]}
        node_missing = [
            (node["id"], evidence_id)
            for node in self.graph["nodes"]
            for evidence_id in node.get("evidence_ids", [])
            if evidence_id not in evidence_ids
        ]
        edge_missing = [
            (edge["id"], evidence_id)
            for edge in self.graph["edges"]
            for evidence_id in edge.get("evidence_ids", [])
            if evidence_id not in evidence_ids
        ]
        assessment_missing = [
            (item["id"], evidence_id)
            for item in self.graph["assessments"]
            for evidence_id in item.get("evidence_ids", [])
            if evidence_id not in evidence_ids
        ]
        self.assertEqual(node_missing, [])
        self.assertEqual(edge_missing, [])
        self.assertEqual(assessment_missing, [])

    def test_assessment_targets_exist(self) -> None:
        node_ids = {item["id"] for item in self.graph["nodes"]}
        missing = [
            item["id"] for item in self.graph["assessments"]
            if item.get("target_entity_id") not in node_ids
        ]
        self.assertEqual(missing, [])

    def test_runtime_graph_preserves_all_endpoint_valid_csv_relations(self) -> None:
        import csv

        with (PROJECT_ROOT / "data" / "entities.csv").open("r", encoding="utf-8-sig", newline="") as file:
            entity_rows = list(csv.DictReader(file))
        with (PROJECT_ROOT / "data" / "relations.csv").open("r", encoding="utf-8-sig", newline="") as file:
            relation_rows = list(csv.DictReader(file))

        entity_ids = {row["entity_id"].strip() for row in entity_rows}
        valid_relation_ids = {
            row["relation_id"].strip()
            for row in relation_rows
            if row["source_entity_id"].strip() in entity_ids
            and row["target_entity_id"].strip() in entity_ids
        }
        graph_relation_ids = {edge["id"] for edge in self.graph["edges"]}

        self.assertEqual(len(self.graph["nodes"]), len(entity_rows))
        self.assertEqual(len(self.graph["edges"]), len(valid_relation_ids))
        self.assertEqual(graph_relation_ids, valid_relation_ids)

    def test_runtime_graph_has_no_duplicate_assessment_semantics(self) -> None:
        assessment_keys = [
            (item.get("target_entity_id"), item.get("type"), item.get("summary"))
            for item in self.graph["assessments"]
        ]

        self.assertEqual(len(assessment_keys), len(set(assessment_keys)))

    def test_csv_to_graph_generation_is_repeatable(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            output = Path(tmpdir) / "graph.json"
            completed = subprocess.run(
                [
                    sys.executable,
                    str(PROJECT_ROOT / "scripts" / "convert_csv_to_graph.py"),
                    "--output",
                    str(output),
                ],
                cwd=PROJECT_ROOT,
                check=False,
                text=True,
                capture_output=True,
            )
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            generated = json.loads(output.read_text(encoding="utf-8"))

        self.assertEqual(len(generated["nodes"]), len(self.graph["nodes"]))
        self.assertEqual(len(generated["edges"]), len(self.graph["edges"]))
        self.assertEqual(len(generated["evidence"]), len(self.graph["evidence"]))
        self.assertEqual(len(generated["assessments"]), len(self.graph["assessments"]))


if __name__ == "__main__":
    unittest.main()
