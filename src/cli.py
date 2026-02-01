# -*- coding: utf-8 -*-
"""
命令行接口模块
Command Line Interface Module

本模块提供项目的命令行界面，支持多种操作模式。
"""

import os
import sys
import argparse
import json
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime
import textwrap

try:
    from . import CodeSizeOptimizer
    from .feature_extractor import FeatureExtractor
    from .llvm_pass_manager import LLVMPassManager
    from .result_evaluator import ResultEvaluator
    ML_AVAILABLE = True
except ImportError:
    ML_AVAILABLE = False


class CLI:
    """
    命令行接口

    提供项目的命令行操作界面。

    使用示例：
        python -m src.cli optimize program.c -s standard
        python -m src.cli search program.c -n 100
        python -m src.cli batch -i input.txt -o results/
    """

    def __init__(self):
        """初始化命令行接口"""
        self.parser = self._create_parser()
        self.logger = self._setup_logging()

    def _setup_logging(self) -> logging.Logger:
        """配置日志"""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s'
        )
        return logging.getLogger(__name__)

    def _create_parser(self) -> argparse.ArgumentParser:
        """创建参数解析器"""
        parser = argparse.ArgumentParser(
            description=textwrap.dedent("""
                AI驱动代码体积优化器
                ===================

                本工具利用人工智能技术对C/C++程序进行代码体积优化。

                主要功能：
                - 提取程序特征
                - 智能选择LLVM优化Pass
                - 迭代编译搜索最优配置
                - 评估优化效果并生成报告

                示例：
                    %(prog)s optimize program.c -s standard
                    %(prog)s search program.c -n 100
                    %(prog)s compare prog1.c prog2.c
            """),
            formatter_class=argparse.RawDescriptionHelpFormatter
        )

        # 全局参数
        parser.add_argument(
            "-v", "--verbose",
            action="store_true",
            help="启用详细输出"
        )
        parser.add_argument(
            "-c", "--config",
            default="config/optimizer_config.yaml",
            help="配置文件路径（默认：config/optimizer_config.yaml）"
        )
        parser.add_argument(
            "--clang",
            default="clang",
            help="Clang编译器路径（默认：clang）"
        )

        # 子命令
        subparsers = parser.add_subparsers(
            dest="command",
            title="可用命令",
            description="执行不同操作的命令"
        )

        # optimize命令
        self._add_optimize_command(subparsers)

        # search命令
        self._add_search_command(subparsers)

        # compare命令
        self._add_compare_command(subparsers)

        # batch命令
        self._add_batch_command(subparsers)

        # extract命令
        self._add_extract_command(subparsers)

        # info命令
        self._add_info_command(subparsers)

        # report命令
        self._add_report_command(subparsers)

        return parser

    def _add_optimize_command(self, subparsers):
        """添加optimize子命令"""
        optimize_parser = subparsers.add_parser(
            "optimize",
            help="优化单个程序",
            description="对指定的C/C++程序进行代码体积优化"
        )
        optimize_parser.add_argument(
            "source",
            help="源文件路径"
        )
        optimize_parser.add_argument(
            "-s", "--strategy",
            choices=["minimal", "standard", "aggressive", "balanced"],
            default="standard",
            help="优化策略（默认：standard）"
        )
        optimize_parser.add_argument(
            "-o", "--output",
            help="输出文件路径"
        )
        optimize_parser.add_argument(
            "--no-benchmark",
            action="store_true",
            help="跳过性能测试"
        )
        optimize_parser.add_argument(
            "-p", "--passes",
            help="自定义Pass列表（逗号分隔）"
        )

    def _add_search_command(self, subparsers):
        """添加search子命令"""
        search_parser = subparsers.add_parser(
            "search",
            help="搜索最优配置",
            description="使用搜索算法寻找最优的代码优化配置"
        )
        search_parser.add_argument(
            "source",
            help="源文件路径"
        )
        search_parser.add_argument(
            "-n", "--iterations",
            type=int,
            default=100,
            help="搜索迭代次数（默认：100）"
        )
        search_parser.add_argument(
            "-a", "--algorithm",
            choices=["bayesian", "random", "grid"],
            default="bayesian",
            help="搜索算法（默认：bayesian）"
        )
        search_parser.add_argument(
            "-o", "--output",
            help="输出结果文件路径"
        )
        search_parser.add_argument(
            "--save-history",
            action="store_true",
            help="保存搜索历史"
        )

    def _add_compare_command(self, subparsers):
        """添加compare子命令"""
        compare_parser = subparsers.add_parser(
            "compare",
            help="比较优化策略",
            description="比较不同优化策略的效果"
        )
        compare_parser.add_argument(
            "sources",
            nargs="+",
            help="源文件路径列表"
        )
        compare_parser.add_argument(
            "-s", "--strategies",
            nargs="+",
            choices=["minimal", "standard", "aggressive", "balanced"],
            default=["minimal", "standard", "aggressive", "balanced"],
            help="要比较的策略列表（默认：全部）"
        )
        compare_parser.add_argument(
            "-o", "--output",
            help="输出报告路径"
        )
        compare_parser.add_argument(
            "--json",
            action="store_true",
            help="输出JSON格式"
        )

    def _add_batch_command(self, subparsers):
        """添加batch子命令"""
        batch_parser = subparsers.add_parser(
            "batch",
            help="批量处理",
            description="批量处理多个程序"
        )
        batch_parser.add_argument(
            "-i", "--input",
            required=True,
            help="输入文件列表（每行一个源文件路径）"
        )
        batch_parser.add_argument(
            "-o", "--output-dir",
            default="batch_results",
            help="输出目录（默认：batch_results）"
        )
        batch_parser.add_argument(
            "-s", "--strategy",
            choices=["minimal", "standard", "aggressive", "balanced"],
            default="standard",
            help="优化策略（默认：standard）"
        )
        batch_parser.add_argument(
            "--parallel",
            type=int,
            default=1,
            help="并行处理数（默认：1）"
        )

    def _add_extract_command(self, subparsers):
        """添加extract子命令"""
        extract_parser = subparsers.add_parser(
            "extract",
            help="提取特征",
            description="提取程序的特征信息"
        )
        extract_parser.add_argument(
            "source",
            help="源文件路径"
        )
        extract_parser.add_argument(
            "-o", "--output",
            help="输出文件路径"
        )
        extract_parser.add_argument(
            "--format",
            choices=["json", "yaml", "text"],
            default="json",
            help="输出格式（默认：json）"
        )

    def _add_info_command(self, subparsers):
        """添加info子命令"""
        info_parser = subparsers.add_parser(
            "info",
            help="显示信息",
            description="显示系统和编译器信息"
        )
        info_parser.add_argument(
            "--full",
            action="store_true",
            help="显示完整信息"
        )

    def _add_report_command(self, subparsers):
        """添加report子命令"""
        report_parser = subparsers.add_parser(
            "report",
            help="生成报告",
            description="从已有结果生成报告"
        )
        report_parser.add_argument(
            "input",
            help="输入数据文件（JSON格式）"
        )
        report_parser.add_argument(
            "-o", "--output",
            help="输出报告路径"
        )
        report_parser.add_argument(
            "--format",
            choices=["markdown", "html"],
            default="markdown",
            help="报告格式（默认：markdown）"
        )

    def run(self, args: Optional[List[str]] = None):
        """
        运行命令行接口

        Args:
            args: 命令行参数
        """
        parsed_args = self.parser.parse_args(args)

        # 设置日志级别
        if parsed_args.verbose:
            logging.getLogger().setLevel(logging.DEBUG)

        # 处理命令
        try:
            if parsed_args.command == "optimize":
                self._cmd_optimize(parsed_args)
            elif parsed_args.command == "search":
                self._cmd_search(parsed_args)
            elif parsed_args.command == "compare":
                self._cmd_compare(parsed_args)
            elif parsed_args.command == "batch":
                self._cmd_batch(parsed_args)
            elif parsed_args.command == "extract":
                self._cmd_extract(parsed_args)
            elif parsed_args.command == "info":
                self._cmd_info(parsed_args)
            elif parsed_args.command == "report":
                self._cmd_report(parsed_args)
            else:
                self.parser.print_help()

        except Exception as e:
            self.logger.error(f"执行失败: {e}")
            if parsed_args.verbose:
                import traceback
                traceback.print_exc()
            sys.exit(1)

    def _cmd_optimize(self, args):
        """处理optimize命令"""
        self.logger.info(f"开始优化: {args.source}")

        optimizer = CodeSizeOptimizer(
            config_path=args.config,
            clang_path=args.clang
        )

        # 创建Pass流水线
        pass_manager = LLVMPassManager()
        if args.passes:
            pass_list = [p.strip() for p in args.passes.split(",")]
            pipeline = pass_manager.create_pipeline(pass_list)
        else:
            pipeline = pass_manager.create_size_optimization_pipeline(args.strategy)

        # 执行优化
        result = optimizer.optimize(
            args.source,
            pass_pipeline=pipeline,
            run_benchmark=not args.no_benchmark
        )

        # 输出结果
        print("\n" + "="*60)
        print("优化结果")
        print("="*60)
        print(f"程序: {result.program_name}")
        print(f".text减小: {result.optimized_result.text_section_reduction_percent:.2f}%")
        print(f"体积减小: {result.optimized_result.size_reduction_percent:.2f}%")
        print(f"性能变化: {result.optimized_result.execution_time_change_percent:+.2f}%")
        print(f"效率得分: {result.optimized_result.efficiency_score:.2f}")
        print(f"约束满足: {'是' if result.optimized_result.passed_constraints else '否'}")
        print("="*60)

    def _cmd_search(self, args):
        """处理search命令"""
        self.logger.info(f"开始搜索优化: {args.source}")

        optimizer = CodeSizeOptimizer(
            config_path=args.config,
            clang_path=args.clang
        )

        # 执行搜索
        result, search_result = optimizer.optimize_with_search(
            args.source,
            n_iterations=args.iterations,
            algorithm=args.algorithm
        )

        # 输出结果
        print("\n" + "="*60)
        print("搜索结果")
        print("="*60)
        print(f"最佳配置: {search_result.best_config}")
        print(f"最佳值: {search_result.best_value:.4f}")
        print(f"迭代次数: {search_result.total_iterations}")
        print(f"收敛: {'是' if search_result.converged else '否'}")
        print("\n优化效果:")
        print(f"  .text减小: {result.optimized_result.text_section_reduction_percent:.2f}%")
        print(f"  体积减小: {result.optimized_result.size_reduction_percent:.2f}%")
        print(f"  性能变化: {result.optimized_result.execution_time_change_percent:+.2f}%")
        print("="*60)

        # 保存结果
        if args.output:
            optimizer.export_results([result], args.output, "json")
            self.logger.info(f"结果已保存: {args.output}")

        # 保存搜索历史
        if args.save_history:
            history_path = args.output or "search_history.json"
            optimizer.searcher.export_search_history(search_result, history_path)

    def _cmd_compare(self, args):
        """处理compare命令"""
        print(f"比较 {len(args.sources)} 个程序的优化策略效果")

        optimizer = CodeSizeOptimizer(
            config_path=args.config,
            clang_path=args.clang
        )

        all_results = {}

        for source in args.sources:
            program_name = os.path.basename(source).split('.')[0]
            print(f"\n处理程序: {program_name}")

            strategy_results = optimizer.compare_strategies(source, args.strategies)
            all_results[program_name] = {
                strategy: {
                    "text_reduction": r.optimized_result.text_section_reduction_percent,
                    "size_reduction": r.optimized_result.size_reduction_percent,
                    "performance_change": r.optimized_result.execution_time_change_percent,
                    "efficiency": r.optimized_result.efficiency_score
                }
                for strategy, r in strategy_results.items()
            }

        # 输出比较结果
        print("\n" + "="*90)
        print("策略比较结果")
        print("="*90)

        for program, results in all_results.items():
            print(f"\n程序: {program}")
            print("-"*90)
            print(f"{'策略':<15} {'.text减小':<12} {'体积减小':<12} {'性能变化':<12} {'效率得分':<12}")
            print("-"*90)

            for strategy, metrics in results.items():
                print(f"{strategy:<15} {metrics['text_reduction']:>8.2f}% "
                      f"{metrics['size_reduction']:>8.2f}% "
                      f"{metrics['performance_change']:>+9.2f}% "
                      f"{metrics['efficiency']:>10.2f}")

        # 保存结果
        if args.output:
            if args.json:
                with open(args.output, 'w') as f:
                    json.dump(all_results, f, indent=2)
            else:
                optimizer.generate_report(
                    [r for strategy in args.strategies for r in []],
                    args.output
                )
            print(f"\n结果已保存: {args.output}")

    def _cmd_batch(self, args):
        """处理batch命令"""
        print(f"批量处理: {args.input}")

        # 读取输入文件
        with open(args.input, 'r') as f:
            sources = [line.strip() for line in f if line.strip()]

        optimizer = CodeSizeOptimizer(
            config_path=args.config,
            clang_path=args.clang
        )

        # 创建输出目录
        os.makedirs(args.output_dir, exist_ok=True)

        # 批量优化
        results = optimizer.optimize_batch(
            sources,
            pipeline_strategy=args.strategy,
            parallel=args.parallel > 1
        )

        # 生成汇总报告
        print(f"\n处理完成: {len(results)}/{len(sources)} 个程序")

        summary = optimizer.evaluator.analyze_trends(
            [r.optimized_result for r in results]
        )

        print("\n汇总统计:")
        print(f"  平均体积减小: {summary['volume_reduction']['mean']:.2f}%")
        print(f"  平均性能变化: {summary['performance_change']['mean']:+.2f}%")
        print(f"  平均效率得分: {summary['efficiency_score']['mean']:.2f}")

        # 保存结果
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        result_path = os.path.join(args.output_dir, f"batch_results_{timestamp}.json")
        optimizer.export_results(results, result_path, "json")

        report_path = os.path.join(args.output_dir, f"batch_report_{timestamp}.md")
        optimizer.generate_report(results, report_path)

        print(f"\n结果已保存到: {args.output_dir}")

    def _cmd_extract(self, args):
        """处理extract命令"""
        extractor = FeatureExtractor()

        features = extractor.extract_from_source(args.source)

        if args.output:
            if args.format == "json":
                with open(args.output, 'w') as f:
                    json.dump(features.to_dict(), f, indent=2)
            elif args.format == "yaml":
                import yaml
                with open(args.output, 'w') as f:
                    yaml.dump(features.to_dict(), f, default_flow_style=False)
            print(f"特征已保存: {args.output}")
        else:
            # 打印特征
            print(f"\n程序特征: {args.source}")
            print("="*60)

            feature_dict = features.to_dict()
            for name, value in list(feature_dict.items())[:20]:
                print(f"  {name}: {value}")

            print(f"\n（共 {len(feature_dict)} 个特征）")

    def _cmd_info(self, args):
        """处理info命令"""
        optimizer = CodeSizeOptimizer(clang_path=args.clang)
        info = optimizer.get_compiler_info()

        print("\n系统信息")
        print("="*60)
        print(f"Clang路径: {info['clang_path']}")

        if "version" in info:
            print(f"Clang版本: {info['version']}")

        if args.full:
            from .performance_monitor import PerformanceMonitor
            monitor = PerformanceMonitor()
            health = monitor.check_system_health()

            print(f"\nCPU使用率: {health['cpu']['usage_percent']:.1f}%")
            print(f"内存使用率: {health['memory']['used_percent']:.1f}%")
            print(f"磁盘使用率: {health['disk']['used_percent']:.1f}%")

            recommendations = monitor.get_compilation_recommendations()
            print(f"\n建议并行编译数: {recommendations['suggested_parallel_compiles']}")

    def _cmd_report(self, args):
        """处理report命令"""
        with open(args.input, 'r') as f:
            data = json.load(f)

        optimizer = ResultEvaluator()

        print(f"从 {args.input} 生成报告")

        output = args.output or args.input.replace(".json", "_report.md")
        optimizer.generate_report(data.get("experiment_results", []), output)

        print(f"报告已生成: {output}")


def main():
    """主函数"""
    cli = CLI()
    cli.run()


if __name__ == "__main__":
    main()
