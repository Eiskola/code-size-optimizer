# -*- coding: utf-8 -*-
"""
AI驱动代码体积优化器主程序
AI-Driven Code Size Optimizer - Main Program

本模块整合了所有功能模块，提供了完整的代码体积优化解决方案。

主要功能：
1. 程序特征提取与分析
2. LLVM Pass智能组合
3. 编译器自动化执行
4. 优化效果评估
5. 迭代编译搜索
6. 实验报告生成

使用示例：
    from src import CodeSizeOptimizer

    optimizer = CodeSizeOptimizer(config_path="config/optimizer_config.yaml")

    # 单程序优化
    result = optimizer.optimize("path/to/program.c")

    # 批量优化
    results = optimizer.optimize_batch(["prog1.c", "prog2.c"])

    # 生成报告
    optimizer.generate_report("results/report.md")
"""

import os
import sys
import json
import time
import logging
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass

import yaml

from .feature_extractor import FeatureExtractor, ProgramFeatures
from .llvm_pass_manager import LLVMPassManager, PassPipeline
from .compiler_executor import CompilerExecutor, CompilationResult, PerformanceResult
from .result_evaluator import ResultEvaluator, EvaluationMetrics, ExperimentResult
from .optimizer_search import DynamicPassSearcher, SearchResult


@dataclass
class OptimizationConfig:
    """优化配置数据类"""
    source_file: str                    # 源文件路径
    output_file: Optional[str] = None   # 输出文件路径
    optimization_level: str = "-Oz"     # 基础优化级别
    pass_pipeline: Optional[str] = None # 自定义Pass流水线
    run_benchmark: bool = True          # 是否运行性能测试
    benchmark_iterations: int = 3       # 性能测试迭代次数
    search_optimization: bool = False   # 是否执行搜索优化
    search_iterations: int = 100        # 搜索迭代次数


class CodeSizeOptimizer:
    """
    AI驱动代码体积优化器

    整合了特征提取、Pass管理、编译器执行、结果评估和优化搜索模块，
    提供了完整的代码体积优化解决方案。

    特性：
    1. 自动化程度高，减少人工干预
    2. 支持多种优化策略和搜索算法
    3. 提供详细的实验报告和分析
    4. 支持批量处理和批量报告生成
    5. 模块化设计，易于扩展

    使用示例：
        optimizer = CodeSizeOptimizer()
        result = optimizer.optimize("program.c")
        print(f"体积减小: {result.optimized_result.size_reduction_percent:.2f}%")
    """

    def __init__(
        self,
        config_path: Optional[str] = None,
        clang_path: str = "clang"
    ):
        """
        初始化代码体积优化器

        Args:
            config_path: 配置文件路径
            clang_path: Clang编译器路径
        """
        self._setup_logging()

        # 加载配置
        self.config = self._load_config(config_path)

        # 初始化模块
        self._init_modules(clang_path)

        # 设置工作目录
        self._setup_directories()

        self.logger.info("代码体积优化器初始化完成")

    def _setup_logging(self):
        """配置日志系统"""
        log_level = logging.INFO
        log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'

        logging.basicConfig(
            level=log_level,
            format=log_format
        )
        self.logger = logging.getLogger(__name__)

    def _load_config(self, config_path: Optional[str]) -> Dict:
        """加载配置文件"""
        # 默认配置
        default_config = {
            "compiler": {
                "clang_path": "clang",
                "baseline_optimization": "-Oz",
                "max_parallel_compiles": 4
            },
            "search": {
                "algorithm": "bayesian",
                "max_iterations": 100,
                "n_workers": 2
            },
            "performance_constraints": {
                "max_performance_degradation": 5.0
            },
            "output": {
                "results_dir": "./results",
                "log_level": "INFO"
            }
        }

        if config_path and os.path.exists(config_path):
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    config = yaml.safe_load(f)
                    # 深度合并配置
                    default_config = self._merge_config(default_config, config)
                    self.logger.info(f"已加载配置文件: {config_path}")
            except Exception as e:
                self.logger.warning(f"加载配置文件失败: {e}，使用默认配置")
        else:
            self.logger.info("使用默认配置")

        return default_config

    def _merge_config(self, base: Dict, override: Dict) -> Dict:
        """深度合并配置字典"""
        result = base.copy()
        for key, value in override.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = self._merge_config(result[key], value)
            else:
                result[key] = value
        return result

    def _init_modules(self, clang_path: str):
        """初始化各功能模块"""
        # 特征提取器
        feature_config = self.config.get("features", {})
        self.feature_extractor = FeatureExtractor(feature_config)

        # Pass管理器
        pass_config = self.config.get("passes", {})
        self.pass_manager = LLVMPassManager(pass_config)

        # 编译器执行器
        compiler_config = self.config.get("compiler", {})
        # 调试：打印配置中的clang_path
        self.logger.debug(f"配置中的clang_path: {compiler_config.get('clang_path', '未设置')}")
        self.logger.debug(f"传入的clang_path参数: {clang_path}")
        
        # 优先使用配置文件中的clang_path，如果未设置或为空字符串则使用参数值
        config_clang_path = compiler_config.get("clang_path", "")
        if not config_clang_path or config_clang_path == "clang":
            compiler_config["clang_path"] = clang_path
        self.logger.debug(f"最终使用的clang_path: {compiler_config.get('clang_path')}")
        
        self.compiler = CompilerExecutor(compiler_config)

        # 结果评估器
        eval_config = self.config.get("performance_constraints", {})
        self.evaluator = ResultEvaluator(eval_config)

        # 动态Pass搜索器（传入 pass_discovery）
        search_config = self.config.get("search", {})
        self.searcher = DynamicPassSearcher(search_config, self.pass_manager, self.pass_manager.pass_discovery)

    def _setup_directories(self):
        """设置工作目录"""
        output_config = self.config.get("output", {})
        self.results_dir = output_config.get("results_dir", "./results")

        # 创建必要的目录
        for dir_path in [self.results_dir]:
            if dir_path and not os.path.exists(dir_path):
                try:
                    os.makedirs(dir_path)
                    self.logger.info(f"创建目录: {dir_path}")
                except Exception as e:
                    self.logger.warning(f"创建目录失败: {e}")

    def set_clang_path(self, path: str):
        """
        设置Clang编译器路径

        Args:
            path: Clang可执行文件路径
        """
        self.compiler.clang_path = path
        self.compiler._detect_compiler()
        self.logger.info(f"Clang路径已设置为: {path}")

    def get_compiler_info(self) -> Dict[str, Any]:
        """
        获取编译器信息

        Returns:
            编译器信息字典
        """
        return self.compiler.get_compiler_info()

    def extract_features(self, source_file: str) -> ProgramFeatures:
        """
        提取程序特征

        Args:
            source_file: 源文件路径

        Returns:
            ProgramFeatures: 程序特征
        """
        self.logger.info(f"提取程序特征: {source_file}")
        return self.feature_extractor.extract_from_source(source_file)

    def create_pipeline(self, strategy: str = "standard") -> PassPipeline:
        """
        创建优化Pass流水线

        Args:
            strategy: 优化策略（minimal, standard, aggressive, balanced）

        Returns:
            PassPipeline: Pass流水线配置
        """
        return self.pass_manager.create_size_optimization_pipeline(strategy)

    def compile_baseline(
        self,
        source_file: str,
        optimization_levels: Optional[List[str]] = None
    ) -> Dict[str, CompilationResult]:
        """
        编译基准版本

        Args:
            source_file: 源文件路径
            optimization_levels: 优化级别列表

        Returns:
            各优化级别的编译结果
        """
        if optimization_levels is None:
            optimization_levels = ["-O0", "-O2", "-O3", "-Oz"]

        self.logger.info(f"编译基准版本: {source_file}")

        results = {}
        for opt_level in optimization_levels:
            output_file = os.path.join(
                self.results_dir,
                f"baseline_{os.path.basename(source_file)}_{opt_level.replace('-', '')}"
            )

            result = self.compiler.compile(source_file, opt_level, output_file)
            results[opt_level] = result

            if result.success:
                self.logger.info(
                    f"  {opt_level}: {result.file_size} bytes, "
                    f"{result.compilation_time:.2f}s"
                )

        return results

    def optimize(
        self,
        source_file: str,
        pass_pipeline: Optional[PassPipeline] = None,
        optimization_level: str = "-Oz",
        run_benchmark: bool = True,
        input_data: Optional[str] = None
    ) -> ExperimentResult:
        """
        执行代码体积优化

        Args:
            source_file: 源文件路径
            pass_pipeline: Pass流水线配置
            optimization_level: 基础优化级别（用于优化版本）
            run_benchmark: 是否运行性能测试
            input_data: 性能测试输入数据

        Returns:
            ExperimentResult: 实验结果
        """
        if not os.path.exists(source_file):
            raise FileNotFoundError(f"源文件不存在: {source_file}")

        program_name = os.path.basename(source_file).split('.')[0]
        self.logger.info(f"开始优化程序: {program_name}")

        # 提取程序特征
        features = self.extract_features(source_file)
        feature_dict = features.to_dict()

        # 编译基准版本（使用-Oz作为基准）
        self.logger.info("编译基准版本...")

        baseline_result = self.compiler.compile(
            source_file,
            optimization_level,  # 使用配置的优化级别（默认-Oz）
            os.path.join(self.results_dir, f"{program_name}_baseline")
        )

        perf_baseline = self.compiler.compile(
            source_file,
            "-O3",
            os.path.join(self.results_dir, f"{program_name}_perf_baseline")
        )

        # 运行性能基准测试
        baseline_time = 0
        if run_benchmark and baseline_result.success:
            perf_result = self.compiler.run_benchmark(
                baseline_result.output_file,
                input_data,
                iterations=3
            )
            baseline_time = perf_result.execution_time

        # 应用优化
        if pass_pipeline is None:
            pass_pipeline = self.pass_manager.create_size_optimization_pipeline("standard")

        pass_string = pass_pipeline.to_cli_string()
        self.logger.info(f"应用Pass流水线: {pass_string}")

        optimized_result = self.compiler.compile_with_passes(
            source_file,
            pass_string,
            os.path.join(self.results_dir, f"{program_name}_optimized"),
            base_optimization=optimization_level
        )

        # 运行优化后的性能测试
        optimized_time = 0
        if run_benchmark and optimized_result.success:
            perf_result = self.compiler.run_benchmark(
                optimized_result.output_file,
                input_data,
                iterations=3
            )
            optimized_time = perf_result.execution_time

        # 评估优化效果
        optimized_metrics = self.evaluator.evaluate(
            baseline_size=baseline_result.file_size,
            optimized_size=optimized_result.file_size,
            baseline_time=baseline_time,
            optimized_time=optimized_time,
            baseline_text_size=baseline_result.text_section_size,
            optimized_text_size=optimized_result.text_section_size,
            baseline_stripped_size=baseline_result.stripped_file_size,
            optimized_stripped_size=optimized_result.stripped_file_size,
            optimization_config=pass_string,
            compilation_time=optimized_result.compilation_time
        )

        # 创建基准指标（用于记录）
        baseline_metrics = EvaluationMetrics(
            original_size=baseline_result.file_size,
            optimized_size=baseline_result.file_size,
            original_execution_time=baseline_time,
            optimized_execution_time=baseline_time
        )

        # 创建实验结果
        experiment_result = ExperimentResult(
            program_name=program_name,
            source_file=source_file,
            baseline_result=baseline_metrics,
            optimized_result=optimized_metrics,
            optimization_config=pass_string,
            timestamp=datetime.now().isoformat(),
            features=feature_dict
        )

        self.logger.info(
            f"优化完成: 体积减小 {optimized_metrics.size_reduction_percent:.2f}%, "
            f"性能变化 {optimized_metrics.execution_time_change_percent:+.2f}%"
        )

        return experiment_result

    def optimize_with_search(
        self,
        source_file: str,
        n_iterations: Optional[int] = None,
        algorithm: str = "bayesian"
    ) -> Tuple[ExperimentResult, SearchResult]:
        """
        使用搜索算法进行优化

        Args:
            source_file: 源文件路径
            n_iterations: 搜索迭代次数
            algorithm: 搜索算法

        Returns:
            (最佳实验结果, 搜索结果)
        """
        self.logger.info(f"使用{algorithm}算法进行优化搜索...")

        # 编译基准
        baseline_result = self.compiler.compile(
            source_file,
            "-Oz",
            os.path.join(self.results_dir, "search_baseline")
        )

        if not baseline_result.success:
            raise RuntimeError(f"基准编译失败: {baseline_result.error_message}")

        # 提取特征
        features = self.extract_features(source_file)

        # 设置搜索算法
        self.searcher.algorithm = self.searcher.algorithm.__class__(algorithm)
        if n_iterations:
            self.searcher.max_iterations = n_iterations

        # 执行搜索
        search_result = self.searcher.search(
            compiler_executor=self.compiler,
            source_file=source_file,
            baseline_result=baseline_result.to_dict()
        )

        # 使用最佳配置进行最终优化
        best_config = search_result.best_config
        pass_list = self.searcher._build_pass_list(
            best_config.get("passes", "standard"),
            best_config.get("inline_threshold", 50),
            best_config.get("enable_merging", True),
            best_config.get("enable_strip", True)
        )

        pass_string = " ".join(pass_list)
        self.logger.info(f"使用最佳配置: {pass_string}")

        # 重新编译最佳配置
        optimized_result = self.compiler.compile_with_passes(
            source_file,
            pass_string,
            os.path.join(self.results_dir, "search_optimized"),
            base_optimization="-Oz"
        )

        # 评估
        optimized_metrics = self.evaluator.evaluate(
            baseline_size=baseline_result.file_size,
            optimized_size=optimized_result.file_size,
            baseline_time=0,
            optimized_time=0,
            baseline_text_size=baseline_result.text_section_size,
            optimized_text_size=optimized_result.text_section_size,
            baseline_stripped_size=baseline_result.stripped_file_size,
            optimized_stripped_size=optimized_result.stripped_file_size,
            optimization_config=pass_string,
            compilation_time=optimized_result.compilation_time
        )

        experiment_result = ExperimentResult(
            program_name=os.path.basename(source_file).split('.')[0],
            source_file=source_file,
            baseline_result=EvaluationMetrics(
                original_size=baseline_result.file_size
            ),
            optimized_result=optimized_metrics,
            optimization_config=pass_string,
            timestamp=datetime.now().isoformat(),
            features=features.to_dict()
        )

        return experiment_result, search_result

    def optimize_batch(
        self,
        source_files: List[str],
        pipeline_strategy: str = "standard",
        parallel: bool = False
    ) -> List[ExperimentResult]:
        """
        批量优化多个程序

        Args:
            source_files: 源文件列表
            pipeline_strategy: 优化策略
            parallel: 是否并行处理

        Returns:
            实验结果列表
        """
        results = []

        if parallel:
            import concurrent.futures

            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
                futures = {
                    executor.submit(
                        self.optimize,
                        f,
                        self.pass_manager.create_size_optimization_pipeline(pipeline_strategy)
                    ): f for f in source_files
                }

                for future in concurrent.futures.as_completed(futures):
                    source_file = futures[future]
                    try:
                        result = future.result()
                        results.append(result)
                    except Exception as e:
                        self.logger.error(f"处理 {source_file} 时出错: {e}")
        else:
            for source_file in source_files:
                try:
                    result = self.optimize(
                        source_file,
                        self.pass_manager.create_size_optimization_pipeline(pipeline_strategy)
                    )
                    results.append(result)
                except Exception as e:
                    self.logger.error(f"处理 {source_file} 时出错: {e}")

        return results

    def compare_strategies(
        self,
        source_file: str,
        strategies: Optional[List[str]] = None
    ) -> Dict[str, ExperimentResult]:
        """
        比较不同优化策略的效果

        Args:
            source_file: 源文件路径
            strategies: 策略列表

        Returns:
            各策略的实验结果
        """
        if strategies is None:
            strategies = ["minimal", "standard", "aggressive", "balanced"]

        self.logger.info(f"比较优化策略: {strategies}")

        results = {}

        for strategy in strategies:
            self.logger.info(f"测试策略: {strategy}")
            try:
                pipeline = self.pass_manager.create_size_optimization_pipeline(strategy)
                result = self.optimize(source_file, pipeline)
                results[strategy] = result
            except Exception as e:
                self.logger.error(f"策略 {strategy} 测试失败: {e}")

        return results

    def generate_report(
        self,
        results: List[ExperimentResult],
        output_path: str,
        format: str = "markdown"
    ):
        """
        生成实验报告

        Args:
            results: 实验结果列表
            output_path: 输出文件路径
            format: 报告格式（markdown, html）
        """
        self.logger.info(f"生成实验报告: {output_path}")

        if format == "markdown":
            self.evaluator.generate_report(results, output_path)
        elif format == "html":
            # 转换为HTML
            markdown_path = output_path.replace(".html", ".md")
            self.evaluator.generate_report(results, markdown_path)
            # 这里可以添加Markdown到HTML的转换
        else:
            self.logger.warning(f"不支持的格式: {format}")

    def export_results(
        self,
        results: List[ExperimentResult],
        output_path: str,
        format: str = "json"
    ):
        """
        导出实验结果

        Args:
            results: 实验结果列表
            output_path: 输出文件路径
            format: 导出格式（json, csv）
        """
        self.evaluator.export_results(results, output_path, format)

    def run_full_experiment(
        self,
        source_files: List[str],
        output_prefix: str = "experiment"
    ) -> Dict[str, Any]:
        """
        运行完整的优化实验

        Args:
            source_files: 源文件列表
            output_prefix: 输出文件前缀

        Returns:
            实验摘要
        """
        self.logger.info("开始完整优化实验")
        experiment_start = time.time()

        all_results = []

        for source_file in source_files:
            self.logger.info(f"\n{'='*60}")
            self.logger.info(f"处理程序: {source_file}")
            self.logger.info(f"{'='*60}")

            try:
                # 比较不同策略
                strategy_results = self.compare_strategies(source_file)

                # 选择最佳策略进行搜索优化（基于体积减小）
                best_strategy = max(
                    strategy_results.items(),
                    key=lambda x: x[1].optimized_result.size_reduction_percent
                )[0]

                self.logger.info(f"选择最佳策略: {best_strategy}")

                # 使用搜索算法进一步优化
                search_result, opt_result = self.optimize_with_search(
                    source_file,
                    n_iterations=50
                )

                all_results.append(search_result)

            except Exception as e:
                self.logger.error(f"处理 {source_file} 时出错: {e}")
                continue

        # 生成报告
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_path = os.path.join(
            self.results_dir,
            f"{output_prefix}_report_{timestamp}.md"
        )
        self.generate_report(all_results, report_path)

        # 导出数据
        data_path = os.path.join(
            self.results_dir,
            f"{output_prefix}_data_{timestamp}.json"
        )
        self.export_results(all_results, data_path)

        experiment_time = time.time() - experiment_start

        # 生成摘要
        summary = {
            "experiment_time": experiment_time,
            "programs_processed": len(all_results),
            "total_results": len(all_results),
            "report_path": report_path,
            "data_path": data_path,
            "timestamp": timestamp
        }

        self.logger.info(f"\n{'='*60}")
        self.logger.info("实验完成")
        self.logger.info(f"处理程序数: {len(all_results)}")
        self.logger.info(f"总耗时: {experiment_time:.2f}秒")
        self.logger.info(f"报告路径: {report_path}")
        self.logger.info(f"数据路径: {data_path}")
        self.logger.info(f"{'='*60}")

        return summary

    def get_pass_suggestions(self) -> List[Dict[str, Any]]:
        """
        获取优化建议

        Returns:
            建议列表
        """
        return self.searcher.get_search_suggestions()

    def print_summary(self, results: List[ExperimentResult]):
        """
        打印结果摘要

        Args:
            results: 实验结果列表
        """
        print("\n" + "="*70)
        print("代码体积优化结果摘要")
        print("="*70)

        for result in results:
            opt = result.optimized_result
            print(f"\n程序: {result.program_name}")
            print(f"  .text优化: {opt.text_section_reduction_percent:.2f}%")
            print(f"  体积优化: {opt.size_reduction_percent:.2f}%")
            print(f"  性能变化: {opt.execution_time_change_percent:+.2f}%")
            print(f"  约束满足: {'是' if opt.passed_constraints else '否'}")

        print("\n" + "="*70)


def main():
    """主函数 - 演示优化器的使用"""
    import argparse

    parser = argparse.ArgumentParser(description="AI驱动代码体积优化器")
    parser.add_argument("source", nargs="?", help="源文件路径")
    parser.add_argument("-c", "--config", help="配置文件路径")
    parser.add_argument("-o", "--output", help="输出文件路径")
    parser.add_argument("-s", "--strategy", default="standard",
                        choices=["minimal", "standard", "aggressive", "balanced"],
                        help="优化策略")
    parser.add_argument("--search", action="store_true",
                        help="使用搜索算法")
    parser.add_argument("--batch", action="store_true",
                        help="批量处理模式")
    parser.add_argument("-v", "--verbose", action="store_true",
                        help="详细输出")

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # 初始化优化器（使用配置文件中的clang路径）
    optimizer = CodeSizeOptimizer(
        config_path=args.config,
        clang_path="/usr/local/llvm-15/bin/clang"
    )

    if args.source:
        if args.batch:
            # 批量处理
            if os.path.isdir(args.source):
                source_files = [
                    os.path.join(args.source, f)
                    for f in os.listdir(args.source)
                    if f.endswith((".c", ".cpp"))
                ]
            else:
                source_files = [args.source]

            results = optimizer.optimize_batch(source_files, args.strategy)
            optimizer.print_summary(results)

            # 生成报告
            if results:
                report_path = args.output or "batch_report.md"
                optimizer.generate_report(results, report_path)

        elif args.search:
            # 使用搜索算法
            result, search_result = optimizer.optimize_with_search(
                args.source,
                n_iterations=50
            )
            print(f"\n最佳配置: {search_result.best_config}")
            print(f"最佳值: {search_result.best_value:.4f}")

            # 打印结果
            optimizer.print_summary([result])

        else:
            # 单程序优化
            pipeline = optimizer.create_pipeline(args.strategy)
            result = optimizer.optimize(args.source, pipeline)

            print(f"\n优化完成!")
            print(f".text减小: {result.optimized_result.text_section_reduction_percent:.2f}%")
            print(f"体积减小: {result.optimized_result.size_reduction_percent:.2f}%")
            print(f"性能变化: {result.optimized_result.execution_time_change_percent:+.2f}%")

    else:
        print("请提供源文件路径")
        parser.print_help()


if __name__ == "__main__":
    main()
