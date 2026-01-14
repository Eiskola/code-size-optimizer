# -*- coding: utf-8 -*-
"""
结果评估模块
Result Evaluation Module

本模块负责评估代码优化效果，计算体积和性能指标。
"""

import os
import json
import statistics
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, field
import logging

logger = logging.getLogger(__name__)


@dataclass
class EvaluationMetrics:
    """评估指标数据类"""

    # 体积指标
    original_size: int = 0                  # 原始大小（字节）
    optimized_size: int = 0                 # 优化后大小（字节）
    size_reduction: int = 0                 # 体积减小量（字节）
    size_reduction_percent: float = 0.0     # 体积减小百分比
    text_section_reduction: int = 0         # .text段减小量
    text_section_reduction_percent: float = 0.0  # .text段减小百分比

    # 性能指标
    original_execution_time: float = 0.0    # 原始执行时间（秒）
    optimized_execution_time: float = 0.0   # 优化后执行时间（秒）
    execution_time_change: float = 0.0      # 执行时间变化
    execution_time_change_percent: float = 0.0  # 执行时间变化百分比

    # 综合指标
    efficiency_score: float = 0.0           # 效率得分
    compression_ratio: float = 0.0          # 压缩比
    performance_preservation: float = 0.0   # 性能保持率

    # 实验信息
    optimization_config: str = ""           # 优化配置
    compilation_time: float = 0.0           # 编译时间
    passed_constraints: bool = True         # 是否满足约束条件

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "original_size": self.original_size,
            "optimized_size": self.optimized_size,
            "size_reduction": self.size_reduction,
            "size_reduction_percent": self.size_reduction_percent,
            "text_section_reduction": self.text_section_reduction,
            "text_section_reduction_percent": self.text_section_reduction_percent,
            "original_execution_time": self.original_execution_time,
            "optimized_execution_time": self.optimized_execution_time,
            "execution_time_change": self.execution_time_change,
            "execution_time_change_percent": self.execution_time_change_percent,
            "efficiency_score": self.efficiency_score,
            "compression_ratio": self.compression_ratio,
            "performance_preservation": self.performance_preservation,
            "optimization_config": self.optimization_config,
            "compilation_time": self.compilation_time,
            "passed_constraints": self.passed_constraints
        }

    def to_summary(self) -> str:
        """生成摘要字符串"""
        return (
            f"体积优化: {self.size_reduction_percent:.2f}% "
            f"(减小 {self.size_reduction} bytes), "
            f"性能变化: {self.execution_time_change_percent:+.2f}%, "
            f"效率得分: {self.efficiency_score:.4f}"
        )


@dataclass
class ExperimentResult:
    """实验结果数据类"""
    program_name: str                       # 程序名称
    source_file: str                        # 源文件路径
    baseline_result: EvaluationMetrics      # 基准结果
    optimized_result: EvaluationMetrics     # 优化结果
    optimization_config: str                # 优化配置
    timestamp: str = ""                     # 时间戳
    features: Dict[str, float] = field(default_factory=dict)  # 程序特征

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "program_name": self.program_name,
            "source_file": self.source_file,
            "baseline_result": self.baseline_result.to_dict(),
            "optimized_result": self.optimized_result.to_dict(),
            "optimization_config": self.optimization_config,
            "timestamp": self.timestamp,
            "features": self.features
        }


class ResultEvaluator:
    """
    结果评估器

    负责评估代码优化效果，计算各种体积和性能指标。

    特性：
    1. 计算体积优化效果
    2. 评估性能保持情况
    3. 综合评分和排名
    4. 生成可视化报告
    5. 支持批量结果分析

    使用示例：
        evaluator = ResultEvaluator()
        metrics = evaluator.evaluate(
            baseline_size=10000,
            optimized_size=8500,
            baseline_time=1.5,
            optimized_time=1.6
        )
        print(f"体积减小: {metrics.size_reduction_percent:.2f}%")
    """

    def __init__(self, config: Optional[Dict] = None):
        """
        初始化结果评估器

        Args:
            config: 配置字典
        """
        self.config = config or {}
        self._setup_logging()
        self._load_constraints()

    def _setup_logging(self):
        """配置日志"""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        self.logger = logging.getLogger(__name__)

    def _load_constraints(self):
        """加载约束条件"""
        self.max_performance_degradation = self.config.get(
            "max_performance_degradation", 5.0
        )
        self.min_volume_reduction = self.config.get(
            "min_volume_reduction", 0.0
        )

    def evaluate(
        self,
        baseline_size: int,
        optimized_size: int,
        baseline_time: float,
        optimized_time: float,
        baseline_text_size: int = 0,
        optimized_text_size: int = 0,
        optimization_config: str = "",
        compilation_time: float = 0.0
    ) -> EvaluationMetrics:
        """
        评估优化效果

        Args:
            baseline_size: 基准大小（字节）
            optimized_size: 优化后大小（字节）
            baseline_time: 基准执行时间（秒）
            optimized_time: 优化后执行时间（秒）
            baseline_text_size: 基准.text段大小
            optimized_text_size: 优化后.text段大小
            optimization_config: 优化配置字符串
            compilation_time: 编译时间

        Returns:
            EvaluationMetrics: 评估指标
        """
        metrics = EvaluationMetrics()

        # 体积指标计算
        metrics.original_size = baseline_size
        metrics.optimized_size = optimized_size
        metrics.size_reduction = baseline_size - optimized_size

        if baseline_size > 0:
            metrics.size_reduction_percent = (
                metrics.size_reduction / baseline_size * 100
            )
            metrics.compression_ratio = optimized_size / baseline_size

        # .text段指标计算
        if baseline_text_size > 0:
            metrics.text_section_reduction = baseline_text_size - optimized_text_size
            metrics.text_section_reduction_percent = (
                metrics.text_section_reduction / baseline_text_size * 100
            )

        # 性能指标计算
        metrics.original_execution_time = baseline_time
        metrics.optimized_execution_time = optimized_time

        if baseline_time > 0:
            metrics.execution_time_change = optimized_time - baseline_time
            metrics.execution_time_change_percent = (
                metrics.execution_time_change / baseline_time * 100
            )

        # 综合评分
        metrics.efficiency_score = self._calculate_efficiency_score(metrics)

        # 性能保持率（100%表示完全保持）
        if baseline_time > 0:
            metrics.performance_preservation = max(
                0,
                100 - abs(metrics.execution_time_change_percent)
            )

        # 约束检查
        metrics.passed_constraints = self._check_constraints(metrics)

        # 其他信息
        metrics.optimization_config = optimization_config
        metrics.compilation_time = compilation_time

        return metrics

    def _calculate_efficiency_score(self, metrics: EvaluationMetrics) -> float:
        """
        计算效率得分

        效率得分综合考虑体积减小和性能影响。
        体积减小带来正向贡献，性能下降带来负向惩罚。

        Args:
            metrics: 评估指标

        Returns:
            float: 效率得分（越高越好）
        """
        # 体积得分（0-100分）
        volume_score = min(100, metrics.size_reduction_percent * 10)

        # 性能调整（如果性能下降，扣分）
        perf_penalty = 0
        if metrics.execution_time_change_percent > 0:
            # 性能下降，按比例扣分
            perf_penalty = min(50, metrics.execution_time_change_percent * 5)
        else:
            # 性能提升，获得额外加分
            perf_penalty = metrics.execution_time_change_percent * 2

        # 综合得分
        efficiency = volume_score - perf_penalty

        return max(0, efficiency)

    def _check_constraints(self, metrics: EvaluationMetrics) -> bool:
        """
        检查是否满足约束条件

        Args:
            metrics: 评估指标

        Returns:
            bool: 是否满足所有约束
        """
        # 性能约束
        if metrics.execution_time_change_percent > self.max_performance_degradation:
            self.logger.warning(
                f"性能约束违反: "
                f"执行时间变化 {metrics.execution_time_change_percent:.2f}% "
                f"超过限制 {self.max_performance_degradation}%"
            )
            return False

        # 体积约束（可选）
        if metrics.size_reduction_percent < self.min_volume_reduction:
            self.logger.warning(
                f"体积优化不足: "
                f"减小 {metrics.size_reduction_percent:.2f}% "
                f"低于目标 {self.min_volume_reduction}%"
            )
            # 这不一定是失败，只是警告
            # return False

        return True

    def compare_configurations(
        self,
        results: Dict[str, EvaluationMetrics]
    ) -> Dict[str, Any]:
        """
        比较不同优化配置的效果

        Args:
            results: 配置名称到评估指标的字典

        Returns:
            比较分析结果
        """
        if not results:
            return {}

        comparison = {
            "best_configuration": None,
            "best_volume_reduction": None,
            "best_performance": None,
            "best_efficiency": None,
            "configurations": {}
        }

        best_volume = None
        best_performance = None
        best_efficiency = None

        for config_name, metrics in results.items():
            comparison["configurations"][config_name] = metrics.to_dict()

            # 最佳体积优化
            if best_volume is None or metrics.size_reduction_percent > best_volume[1]:
                best_volume = (config_name, metrics.size_reduction_percent)

            # 最佳性能保持
            if best_performance is None or (
                abs(metrics.execution_time_change_percent) <
                abs(best_performance[1])
            ):
                best_performance = (
                    config_name,
                    metrics.execution_time_change_percent
                )

            # 最佳效率得分
            if best_efficiency is None or metrics.efficiency_score > best_efficiency[1]:
                best_efficiency = (config_name, metrics.efficiency_score)

        comparison["best_volume_reduction"] = {
            "configuration": best_volume[0],
            "reduction_percent": best_volume[1]
        }
        comparison["best_performance"] = {
            "configuration": best_performance[0],
            "change_percent": best_performance[1]
        }
        comparison["best_efficiency"] = {
            "configuration": best_efficiency[0],
            "efficiency_score": best_efficiency[1]
        }

        # 推荐最佳综合配置
        valid_configs = [
            (name, m) for name, m in results.items()
            if m.passed_constraints
        ]
        if valid_configs:
            best_overall = max(
                valid_configs,
                key=lambda x: x[1].efficiency_score
            )
            comparison["best_overall"] = {
                "configuration": best_overall[0],
                "efficiency_score": best_overall[1].efficiency_score
            }

        return comparison

    def generate_report(
        self,
        experiment_results: List[ExperimentResult],
        output_path: str
    ):
        """
        生成实验报告

        Args:
            experiment_results: 实验结果列表
            output_path: 输出文件路径
        """
        report_lines = []
        report_lines.append("# 代码体积优化实验报告\n")
        report_lines.append(f"生成时间: {experiment_results[0].timestamp if experiment_results else 'N/A'}\n")
        report_lines.append(f"程序数量: {len(experiment_results)}\n")

        # 总体摘要
        report_lines.append("## 总体摘要\n")
        report_lines.append("| 程序名称 | 体积减小 | 性能变化 | 效率得分 | 约束满足 |\n")
        report_lines.append("|----------|----------|----------|----------|----------|\n")

        total_size_reduction = 0
        total_original_size = 0

        for result in experiment_results:
            opt = result.optimized_result
            baseline = result.baseline_result

            total_size_reduction += opt.size_reduction
            total_original_size += baseline.original_size

            status = "✓" if opt.passed_constraints else "✗"
            report_lines.append(
                f"| {result.program_name} | "
                f"{opt.size_reduction_percent:.2f}% | "
                f"{opt.execution_time_change_percent:+.2f}% | "
                f"{opt.efficiency_score:.2f} | "
                f"{status} |\n"
            )

        if total_original_size > 0:
            overall_reduction = total_size_reduction / total_original_size * 100
            report_lines.append(f"\n**总体积减小: {overall_reduction:.2f}%**\n")

        # 详细结果
        report_lines.append("\n## 详细结果\n")

        for result in experiment_results:
            report_lines.append(f"### {result.program_name}\n")
            report_lines.append(f"源文件: `{result.source_file}`\n\n")

            opt = result.optimized_result
            baseline = result.baseline_result

            report_lines.append("#### 体积指标\n")
            report_lines.append(f"- 原始大小: {baseline.original_size} bytes\n")
            report_lines.append(f"- 优化后大小: {opt.optimized_size} bytes\n")
            report_lines.append(f"- 体积减小: {opt.size_reduction} bytes ({opt.size_reduction_percent:.2f}%)\n")

            if opt.text_section_reduction > 0:
                report_lines.append(f"- .text段减小: {opt.text_section_reduction} bytes ({opt.text_section_reduction_percent:.2f}%)\n")

            report_lines.append("\n#### 性能指标\n")
            report_lines.append(f"- 原始执行时间: {baseline.original_execution_time:.4f}s\n")
            report_lines.append(f"- 优化后执行时间: {opt.optimized_execution_time:.4f}s\n")
            report_lines.append(f"- 执行时间变化: {opt.execution_time_change:+.4f}s ({opt.execution_time_change_percent:+.2f}%)\n")

            report_lines.append("\n#### 综合评估\n")
            report_lines.append(f"- 压缩比: {opt.compression_ratio:.4f}\n")
            report_lines.append(f"- 效率得分: {opt.efficiency_score:.2f}\n")
            report_lines.append(f"- 性能保持率: {opt.performance_preservation:.2f}%\n")
            report_lines.append(f"- 约束满足: {'是' if opt.passed_constraints else '否'}\n")
            report_lines.append(f"- 优化配置: `{opt.optimization_config}`\n")

            report_lines.append("\n---\n")

        # 写报告文件
        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                f.writelines(report_lines)
            self.logger.info(f"实验报告已生成: {output_path}")
        except Exception as e:
            self.logger.error(f"生成报告时出错: {e}")

    def analyze_trends(
        self,
        results: List[EvaluationMetrics]
    ) -> Dict[str, Any]:
        """
        分析优化趋势

        Args:
            results: 评估指标列表

        Returns:
            趋势分析结果
        """
        if not results:
            return {}

        size_reductions = [r.size_reduction_percent for r in results]
        time_changes = [r.execution_time_change_percent for r in results]
        efficiency_scores = [r.efficiency_score for r in results]

        analysis = {
            "volume_reduction": {
                "mean": statistics.mean(size_reductions),
                "std": statistics.stdev(size_reductions) if len(size_reductions) > 1 else 0,
                "min": min(size_reductions),
                "max": max(size_reductions),
                "median": statistics.median(size_reductions)
            },
            "performance_change": {
                "mean": statistics.mean(time_changes),
                "std": statistics.stdev(time_changes) if len(time_changes) > 1 else 0,
                "min": min(time_changes),
                "max": max(time_changes),
                "median": statistics.median(time_changes)
            },
            "efficiency_score": {
                "mean": statistics.mean(efficiency_scores),
                "std": statistics.stdev(efficiency_scores) if len(efficiency_scores) > 1 else 0,
                "min": min(efficiency_scores),
                "max": max(efficiency_scores),
                "median": statistics.median(efficiency_scores)
            },
            "constraint_pass_rate": sum(1 for r in results if r.passed_constraints) / len(results)
        }

        return analysis

    def export_results(
        self,
        results: List[ExperimentResult],
        output_path: str,
        format: str = "json"
    ):
        """
        导出结果

        Args:
            results: 实验结果列表
            output_path: 输出文件路径
            format: 输出格式（json, csv）
        """
        if format == "json":
            self._export_json(results, output_path)
        elif format == "csv":
            self._export_csv(results, output_path)
        else:
            self.logger.error(f"不支持的导出格式: {format}")

    def _export_json(
        self,
        results: List[ExperimentResult],
        output_path: str
    ):
        """导出为JSON格式"""
        export_data = {
            "experiment_results": [r.to_dict() for r in results],
            "analysis": self.analyze_trends(
                [r.optimized_result for r in results]
            )
        }

        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(export_data, f, ensure_ascii=False, indent=2)
            self.logger.info(f"结果已导出为JSON: {output_path}")
        except Exception as e:
            self.logger.error(f"导出JSON时出错: {e}")

    def _export_csv(
        self,
        results: List[ExperimentResult],
        output_path: str
    ):
        """导出为CSV格式"""
        import csv

        try:
            with open(output_path, 'w', encoding='utf-8', newline='') as f:
                fieldnames = [
                    "program_name", "source_file",
                    "original_size", "optimized_size",
                    "size_reduction_percent",
                    "original_time", "optimized_time",
                    "execution_time_change_percent",
                    "efficiency_score", "passed_constraints",
                    "optimization_config"
                ]

                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()

                for result in results:
                    opt = result.optimized_result
                    row = {
                        "program_name": result.program_name,
                        "source_file": result.source_file,
                        "original_size": opt.original_size,
                        "optimized_size": opt.optimized_size,
                        "size_reduction_percent": opt.size_reduction_percent,
                        "original_time": opt.original_execution_time,
                        "optimized_time": opt.optimized_execution_time,
                        "execution_time_change_percent": opt.execution_time_change_percent,
                        "efficiency_score": opt.efficiency_score,
                        "passed_constraints": opt.passed_constraints,
                        "optimization_config": opt.optimization_config
                    }
                    writer.writerow(row)

            self.logger.info(f"结果已导出为CSV: {output_path}")

        except Exception as e:
            self.logger.error(f"导出CSV时出错: {e}")

    def format_percentage(self, value: float, decimals: int = 2) -> str:
        """
        格式化百分比显示

        Args:
            value: 百分比值
            decimals: 小数位数

        Returns:
            格式化后的字符串
        """
        return f"{value:.{decimals}f}%"

    def format_size(self, size_bytes: int) -> str:
        """
        格式化文件大小显示

        Args:
            size_bytes: 字节数

        Returns:
            格式化后的字符串
        """
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size_bytes < 1024:
                return f"{size_bytes:.2f} {unit}"
            size_bytes /= 1024
        return f"{size_bytes:.2f} TB"
