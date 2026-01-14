# -*- coding: utf-8 -*-
"""
结果评估器测试
Result Evaluator Tests

测试结果评估模块的功能。
"""

import os
import sys
import pytest
from typing import Dict, List

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.result_evaluator import (
    ResultEvaluator,
    EvaluationMetrics,
    ExperimentResult
)


class TestEvaluationMetrics:
    """评估指标测试类"""

    def test_default_values(self):
        """测试默认值"""
        metrics = EvaluationMetrics()

        assert metrics.original_size == 0
        assert metrics.optimized_size == 0
        assert metrics.size_reduction_percent == 0.0

    def test_volume_reduction_calculation(self):
        """测试体积减小计算"""
        metrics = EvaluationMetrics(
            original_size=1000,
            optimized_size=850
        )

        metrics.size_reduction = metrics.original_size - metrics.optimized_size
        metrics.size_reduction_percent = (
            metrics.size_reduction / metrics.original_size * 100
        )

        assert metrics.size_reduction == 150
        assert abs(metrics.size_reduction_percent - 15.0) < 0.01

    def test_performance_change_calculation(self):
        """测试性能变化计算"""
        metrics = EvaluationMetrics(
            original_execution_time=1.0,
            optimized_execution_time=1.05
        )

        metrics.execution_time_change = (
            metrics.optimized_execution_time - metrics.original_execution_time
        )
        metrics.execution_time_change_percent = (
            metrics.execution_time_change / metrics.original_execution_time * 100
        )

        assert metrics.execution_time_change == 0.05
        assert abs(metrics.execution_time_change_percent - 5.0) < 0.01

    def test_to_dict(self):
        """测试字典转换"""
        metrics = EvaluationMetrics(
            original_size=1000,
            optimized_size=800,
            size_reduction_percent=20.0
        )

        result = metrics.to_dict()

        assert isinstance(result, dict)
        assert result["original_size"] == 1000
        assert result["optimized_size"] == 800
        assert result["size_reduction_percent"] == 20.0

    def test_to_summary(self):
        """测试摘要生成"""
        metrics = EvaluationMetrics(
            size_reduction=150,
            size_reduction_percent=15.0,
            execution_time_change_percent=2.0,
            efficiency_score=85.5
        )

        summary = metrics.to_summary()

        assert "15.00%" in summary
        assert "150" in summary
        assert "+2.00%" in summary
        assert "85.5000" in summary


class TestExperimentResult:
    """实验结果测试类"""

    def test_default_values(self):
        """测试默认值"""
        result = ExperimentResult(
            program_name="test",
            source_file="/test/test.c",
            baseline_result=EvaluationMetrics(),
            optimized_result=EvaluationMetrics(),
            optimization_config="-dce -mergefunc"
        )

        assert result.program_name == "test"
        assert result.baseline_result.original_size == 0
        assert len(result.features) == 0

    def test_to_dict(self):
        """测试字典转换"""
        result = ExperimentResult(
            program_name="test",
            source_file="/test/test.c",
            baseline_result=EvaluationMetrics(original_size=1000),
            optimized_result=EvaluationMetrics(optimized_size=800),
            optimization_config="-Oz"
        )

        result_dict = result.to_dict()

        assert isinstance(result_dict, dict)
        assert result_dict["program_name"] == "test"
        assert result_dict["baseline_result"]["original_size"] == 1000
        assert result_dict["optimized_result"]["optimized_size"] == 800


class TestResultEvaluator:
    """结果评估器测试类"""

    def setup_method(self):
        """设置测试环境"""
        self.evaluator = ResultEvaluator()

    def test_evaluate_basic(self):
        """测试基本评估"""
        metrics = self.evaluator.evaluate(
            baseline_size=1000,
            optimized_size=800,
            baseline_time=1.0,
            optimized_time=1.02
        )

        assert metrics.size_reduction == 200
        assert abs(metrics.size_reduction_percent - 20.0) < 0.01
        assert abs(metrics.execution_time_change_percent - 2.0) < 0.01

    def test_evaluate_with_text_section(self):
        """测试带.text段的评估"""
        metrics = self.evaluator.evaluate(
            baseline_size=1000,
            optimized_size=800,
            baseline_time=1.0,
            optimized_time=1.0,
            baseline_text_size=500,
            optimized_text_size=400
        )

        assert metrics.text_section_reduction == 100
        assert abs(metrics.text_section_reduction_percent - 20.0) < 0.01

    def test_efficiency_score_calculation(self):
        """测试效率得分计算"""
        metrics = self.evaluator.evaluate(
            baseline_size=1000,
            optimized_size=800,
            baseline_time=1.0,
            optimized_time=1.0
        )

        # 体积减小20%，效率得分应该接近200
        assert metrics.efficiency_score > 100

    def test_performance_penalty(self):
        """测试性能惩罚"""
        # 无性能下降
        metrics1 = self.evaluator.evaluate(
            baseline_size=1000,
            optimized_size=800,
            baseline_time=1.0,
            optimized_time=0.95  # 性能提升
        )
        score1 = metrics1.efficiency_score

        # 有性能下降
        metrics2 = self.evaluator.evaluate(
            baseline_size=1000,
            optimized_size=800,
            baseline_time=1.0,
            optimized_time=1.1  # 性能下降10%
        )
        score2 = metrics2.efficiency_score

        # 性能提升应该有更高得分
        assert score1 > score2

    def test_constraint_check_pass(self):
        """测试约束检查通过"""
        metrics = self.evaluator.evaluate(
            baseline_size=1000,
            optimized_size=800,
            baseline_time=1.0,
            optimized_time=1.03  # 性能下降3%
        )

        assert metrics.passed_constraints is True

    def test_constraint_check_fail(self):
        """测试约束检查失败"""
        # 设置更严格的约束
        self.evaluator.max_performance_degradation = 2.0

        metrics = self.evaluator.evaluate(
            baseline_size=1000,
            optimized_size=800,
            baseline_time=1.0,
            optimized_time=1.05  # 性能下降5%
        )

        assert metrics.passed_constraints is False

    def test_compare_configurations(self):
        """测试配置比较"""
        results = {
            "strategy1": EvaluationMetrics(
                size_reduction_percent=10.0,
                execution_time_change_percent=1.0,
                efficiency_score=85.0,
                passed_constraints=True
            ),
            "strategy2": EvaluationMetrics(
                size_reduction_percent=15.0,
                execution_time_change_percent=2.0,
                efficiency_score=125.0,
                passed_constraints=True
            ),
            "strategy3": EvaluationMetrics(
                size_reduction_percent=20.0,
                execution_time_change_percent=10.0,
                efficiency_score=100.0,
                passed_constraints=False
            )
        }

        comparison = self.evaluator.compare_configurations(results)

        assert comparison["best_volume_reduction"]["configuration"] == "strategy2"
        assert comparison["best_overall"]["configuration"] == "strategy2"

    def test_analyze_trends(self):
        """测试趋势分析"""
        results = [
            EvaluationMetrics(size_reduction_percent=10.0),
            EvaluationMetrics(size_reduction_percent=15.0),
            EvaluationMetrics(size_reduction_percent=12.0),
            EvaluationMetrics(size_reduction_percent=18.0)
        ]

        analysis = self.evaluator.analyze_trends(results)

        assert "volume_reduction" in analysis
        assert abs(analysis["volume_reduction"]["mean"] - 13.75) < 0.01
        assert abs(analysis["volume_reduction"]["min"] - 10.0) < 0.01
        assert abs(analysis["volume_reduction"]["max"] - 18.0) < 0.01

    def test_format_percentage(self):
        """测试百分比格式化"""
        assert self.evaluator.format_percentage(15.5) == "15.50%"
        assert self.evaluator.format_percentage(100.0, 0) == "100%"

    def test_format_size(self):
        """测试文件大小格式化"""
        assert self.evaluator.format_size(500) == "500.00 B"
        assert self.evaluator.format_size(1024) == "1.00 KB"
        assert self.evaluator.format_size(1048576) == "1.00 MB"


class TestResultExport:
    """结果导出测试类"""

    def setup_method(self):
        """设置测试环境"""
        self.evaluator = ResultEvaluator()

    def test_export_json(self, tmp_path):
        """测试JSON导出"""
        results = [
            ExperimentResult(
                program_name="test",
                source_file="/test/test.c",
                baseline_result=EvaluationMetrics(original_size=1000),
                optimized_result=EvaluationMetrics(optimized_size=800),
                optimization_config="-Oz"
            )
        ]

        output_path = tmp_path / "results.json"
        self.evaluator.export_results(results, str(output_path), "json")

        assert output_path.exists()

        import json
        with open(output_path, 'r') as f:
            data = json.load(f)

        assert "experiment_results" in data
        assert len(data["experiment_results"]) == 1

    def test_export_csv(self, tmp_path):
        """测试CSV导出"""
        results = [
            ExperimentResult(
                program_name="test",
                source_file="/test/test.c",
                baseline_result=EvaluationMetrics(original_size=1000),
                optimized_result=EvaluationMetrics(optimized_size=800),
                optimization_config="-Oz"
            )
        ]

        output_path = tmp_path / "results.csv"
        self.evaluator.export_results(results, str(output_path), "csv")

        assert output_path.exists()

        with open(output_path, 'r') as f:
            content = f.read()

        assert "test" in content
        assert "1000" in content
        assert "800" in content
