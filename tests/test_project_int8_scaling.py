"""Known-answer checks for the scaling sweep summary (no GPU)."""
import unittest

from scripts import project_int8_scaling as scaling


def cell(dimension, rows, fp32, fp16, studied, detection, plain, matmul):
    return {"dimension": dimension, "rows": rows, "status": "ok", "outlier_columns": 10,
            "seconds_median": {"fp32_linear": fp32, "fp16_linear": fp16, "int8_as_studied": studied,
                               "int8_detection_only": detection, "int8_no_outlier_path": plain,
                               "int8_matmul_only": matmul}}


def record(cells, status="complete"):
    return {"purpose": "int8_layer_scaling_sweep", "status": status, "layer": "linear d -> 4d",
            "outlier_column_share": 0.01, "cells": cells,
            "environment": {"gpu_name": "test", "bitsandbytes": "0", "cublas_workspace_config": None}}


class SummaryTests(unittest.TestCase):
    def setUp(self):
        self.record = record([
            cell(1024, 64, fp32=100e-6, fp16=50e-6, studied=400e-6, detection=200e-6, plain=100e-6, matmul=25e-6),
            cell(8192, 64, fp32=900e-6, fp16=300e-6, studied=600e-6, detection=400e-6, plain=250e-6, matmul=100e-6),
            cell(12288, 64, fp32=2000e-6, fp16=800e-6, studied=500e-6, detection=450e-6, plain=400e-6, matmul=200e-6),
            {"dimension": 12288, "rows": 16384, "status": "out_of_memory", "seconds_median": {}},
        ])

    def test_ratios_and_crossover(self):
        summary = scaling.summarize(self.record)
        self.assertEqual(len(summary["cells"]), 3)  # the out-of-memory cell is left out
        first = summary["cells"][0]
        self.assertAlmostEqual(first["speed_relative_to_fp16"]["int8_as_studied"], 0.125)
        self.assertAlmostEqual(first["speed_relative_to_fp32"]["int8_as_studied"], 0.25)
        self.assertAlmostEqual(first["speed_relative_to_fp16"]["int8_matmul_only"], 2.0)
        self.assertAlmostEqual(first["fp16_speed_relative_to_fp32"], 2.0)
        cross = summary["smallest_dimension_where_int8_as_studied_is_faster"]
        self.assertEqual(cross["fp32"]["64"], 8192)   # 900 / 600 = 1.5
        self.assertEqual(cross["fp16"]["64"], 12288)  # 800 / 500 = 1.6; at 8192 it is 0.5

    def test_tf32_baseline_is_reported_when_every_cell_has_it(self):
        self.assertNotIn("fp32_tf32", scaling.summarize(self.record)["smallest_dimension_where_int8_as_studied_is_faster"])
        cells = [cell(1024, 64, 100e-6, 50e-6, 400e-6, 200e-6, 100e-6, 25e-6), cell(8192, 64, 900e-6, 300e-6, 600e-6, 400e-6, 250e-6, 100e-6)]
        cells[0]["seconds_median"]["fp32_tf32_linear"] = 60e-6
        cells[1]["seconds_median"]["fp32_tf32_linear"] = 660e-6
        summary = scaling.summarize(record(cells))
        self.assertAlmostEqual(summary["cells"][0]["speed_relative_to_fp32_tf32"]["int8_as_studied"], 0.15)
        self.assertAlmostEqual(summary["cells"][1]["fp32_tf32_speed_relative_to_fp32"], 900 / 660)
        self.assertEqual(summary["smallest_dimension_where_int8_as_studied_is_faster"]["fp32_tf32"]["64"], 8192)  # 660 / 600
        self.assertIn("FP32 with TF32 enabled", scaling.markdown(summary))

    def test_no_crossover_is_reported_as_none(self):
        summary = scaling.summarize(record([cell(1024, 64, 100e-6, 50e-6, 400e-6, 200e-6, 100e-6, 25e-6)]))
        self.assertIsNone(summary["smallest_dimension_where_int8_as_studied_is_faster"]["fp16"]["64"])
        self.assertIn("none", scaling.markdown(summary))

    def test_incomplete_record_is_rejected(self):
        with self.assertRaises(ValueError):
            scaling.summarize(record([], status="incomplete"))


if __name__ == "__main__":
    unittest.main()
