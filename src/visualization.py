# -*- coding: utf-8 -*-
"""
可视化模块
Visualization Module

本模块提供代码体积优化结果的可视化功能，包括图表生成、数据分析等功能。
"""

import os
import json
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)


@dataclass
class VisualizationConfig:
    """可视化配置数据类"""
    output_dir: str = "./visualizations"
    figure_size: tuple = (10, 6)
    dpi: int = 150
    style: str = "seaborn-v0_8"
    color_scheme: str = "husl"
    save_format: str = "png"
    show_plots: bool = False


class VisualizationGenerator:
    """
    可视化生成器

    提供代码体积优化结果的可视化功能。

    特性：
    1. 支持多种图表类型
    2. 可自定义样式和配色
    3. 支持批量生成图表
    4. 自动保存和展示
    """

    def __init__(self, config: Optional[VisualizationConfig] = None):
        """
        初始化可视化生成器

        Args:
            config: 可视化配置
        """
        self.config = config or VisualizationConfig()
        self._setup_logging()
        self._setup_matplotlib()
        self._create_output_dir()

    def _setup_logging(self):
        """配置日志"""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        self.logger = logging.getLogger(__name__)

    def _setup_matplotlib(self):
        """配置matplotlib"""
        try:
            import matplotlib.pyplot as plt
            import seaborn as sns

            plt.switch_backend("Agg")
            plt.style.use(self.config.style)
            sns.set_palette(self.config.color_scheme)

            self.plt = plt
            self.sns = sns

        except ImportError:
            self.logger.warning("matplotlib/seaborn未安装，可视化功能受限")
            self.plt = None
            self.sns = None

    def _create_output_dir(self):
        """创建输出目录"""
        if not os.path.exists(self.config.output_dir):
            os.makedirs(self.config.output_dir)
            self.logger.info(f"创建可视化输出目录: {self.config.output_dir}")

    def plot_optimization_comparison(
        self,
        results: Dict[str, Dict[str, float]],
        save_path: Optional[str] = None
    ):
        """
        绘制优化效果对比图

        Args:
            results: 优化结果字典
            save_path: 保存路径
        """
        if self.plt is None:
            self.logger.warning("matplotlib未安装，无法生成图表")
            return

        programs = list(results.keys())
        size_reductions = [
            results[p].get("size_reduction_percent", 0)
            for p in programs
        ]
        performance_changes = [
            results[p].get("execution_time_change_percent", 0)
            for p in programs
        ]

        fig, (ax1, ax2) = self.plt.subplots(1, 2, figsize=self.config.figure_size)

        # 体积减小柱状图
        x = range(len(programs))
        bars = ax1.bar(x, size_reductions, color=self.sns.color_palette())
        ax1.set_xlabel('程序')
        ax1.set_ylabel('体积减小 (%)')
        ax1.set_title('代码体积优化效果')
        ax1.set_xticks(x)
        ax1.set_xticklabels(programs, rotation=45, ha='right')
        ax1.axhline(y=0, color='gray', linestyle='--', alpha=0.5)

        # 添加数值标签
        for bar, val in zip(bars, size_reductions):
            ax1.text(
                bar.get_x() + bar.get_width()/2,
                bar.get_height() + 0.5,
                f'{val:.1f}%',
                ha='center', va='bottom', fontsize=8
            )

        # 性能变化柱状图
        bars2 = ax2.bar(x, performance_changes, color=self.sns.color_palette("RdYlGn_r"))
        ax2.set_xlabel('程序')
        ax2.set_ylabel('性能变化 (%)')
        ax2.set_title('运行性能变化')
        ax2.set_xticks(x)
        ax2.set_xticklabels(programs, rotation=45, ha='right')
        ax2.axhline(y=0, color='gray', linestyle='--', alpha=0.5)

        # 添加数值标签
        for bar, val in zip(bars2, performance_changes):
            ax2.text(
                bar.get_x() + bar.get_width()/2,
                bar.get_height() + 0.1,
                f'{val:+.1f}%',
                ha='center', va='bottom', fontsize=8
            )

        self.plt.tight_layout()

        if save_path:
            self.plt.savefig(save_path, dpi=self.config.dpi)
            self.logger.info(f"图表已保存: {save_path}")

        if self.config.show_plots:
            self.plt.show()

        self.plt.close()

    def plot_search_history(
        self,
        search_history: List[Dict],
        save_path: Optional[str] = None
    ):
        """
        绘制搜索历史图

        Args:
            search_history: 搜索历史列表
            save_path: 保存路径
        """
        if self.plt is None:
            return

        iterations = [h.get("number", i) for i, h in enumerate(search_history)]
        values = [h.get("value", 0) for h in search_history]

        fig, ax = self.plt.subplots(figsize=self.config.figure_size)

        ax.plot(iterations, values, 'b-', alpha=0.6, label='优化值')
        ax.fill_between(iterations, values, alpha=0.3)

        # 计算移动平均
        window = min(10, len(values) // 4) if len(values) > 4 else 1
        if window > 1:
            moving_avg = self._moving_average(values, window)
            ax.plot(iterations[window-1:], moving_avg, 'r-', linewidth=2, label='移动平均')

        ax.set_xlabel('迭代次数')
        ax.set_ylabel('优化值')
        ax.set_title('优化搜索历史')
        ax.legend()
        ax.grid(True, alpha=0.3)

        self.plt.tight_layout()

        if save_path:
            self.plt.savefig(save_path, dpi=self.config.dpi)
            self.logger.info(f"图表已保存: {save_path}")

        self.plt.close()

    def _moving_average(self, data: List[float], window: int) -> List[float]:
        """计算移动平均"""
        result = []
        for i in range(len(data) - window + 1):
            result.append(sum(data[i:i+window]) / window)
        return result

    def plot_pass_frequency(
        self,
        pass_usage: Dict[str, int],
        save_path: Optional[str] = None
    ):
        """
        绘制Pass使用频率图

        Args:
            pass_usage: Pass使用频率字典
            save_path: 保存路径
        """
        if self.plt is None:
            return

        passes = list(pass_usage.keys())
        frequencies = list(pass_usage.values())

        # 按频率排序
        sorted_data = sorted(zip(passes, frequencies), key=lambda x: x[1], reverse=True)
        passes, frequencies = zip(*sorted_data)

        fig, ax = self.plt.subplots(figsize=self.config.figure_size)

        colors = self.sns.color_palette("viridis", len(passes))
        bars = ax.barh(range(len(passes)), frequencies, color=colors)

        ax.set_yticks(range(len(passes)))
        ax.set_yticklabels(passes)
        ax.set_xlabel('使用频率')
        ax.set_title('LLVM Pass使用频率分析')
        ax.invert_yaxis()

        # 添加数值标签
        for bar, val in zip(bars, frequencies):
            ax.text(bar.get_width() + 0.5, bar.get_y() + bar.get_height()/2,
                   str(val), va='center', fontsize=8)

        self.plt.tight_layout()

        if save_path:
            self.plt.savefig(save_path, dpi=self.config.dpi)
            self.logger.info(f"图表已保存: {save_path}")

        self.plt.close()

    def plot_efficiency_scores(
        self,
        results: Dict[str, Dict[str, float]],
        save_path: Optional[str] = None
    ):
        """
        绘制效率得分对比图

        Args:
            results: 优化结果字典
            save_path: 保存路径
        """
        if self.plt is None:
            return

        programs = list(results.keys())
        efficiency_scores = [
            results[p].get("efficiency_score", 0)
            for p in programs
        ]

        fig, ax = self.plt.subplots(figsize=self.config.figure_size)

        colors = ['green' if s > 50 else 'orange' if s > 25 else 'red'
                  for s in efficiency_scores]
        bars = ax.bar(programs, efficiency_scores, color=colors)

        ax.set_xlabel('程序')
        ax.set_ylabel('效率得分')
        ax.set_title('优化效率得分对比')
        ax.axhline(y=50, color='green', linestyle='--', alpha=0.5, label='良好')
        ax.axhline(y=25, color='orange', linestyle='--', alpha=0.5, label='一般')

        # 添加数值标签
        for bar, val in zip(bars, efficiency_scores):
            ax.text(bar.get_x() + bar.get_width()/2,
                   bar.get_height() + 1,
                   f'{val:.1f}', ha='center', va='bottom', fontsize=9)

        ax.legend()

        self.plt.tight_layout()

        if save_path:
            self.plt.savefig(save_path, dpi=self.config.dpi)
            self.logger.info(f"图表已保存: {save_path}")

        self.plt.close()

    def plot_feature_importance(
        self,
        importance: Dict[str, float],
        save_path: Optional[str] = None
    ):
        """
        绘制特征重要性图

        Args:
            importance: 特征重要性字典
            save_path: 保存路径
        """
        if self.plt is None:
            return

        # 排序
        sorted_importance = dict(sorted(importance.items(), key=lambda x: x[1], reverse=True))

        features = list(sorted_importance.keys())[:15]  # 只显示前15个
        values = [sorted_importance[f] for f in features]

        fig, ax = self.plt.subplots(figsize=self.config.figure_size)

        colors = self.sns.color_palette("Blues_r", len(features))
        bars = ax.barh(range(len(features)), values, color=colors)

        ax.set_yticks(range(len(features)))
        ax.set_yticklabels(features)
        ax.set_xlabel('重要性')
        ax.set_title('特征重要性分析（Top 15）')
        ax.invert_yaxis()

        self.plt.tight_layout()

        if save_path:
            self.plt.savefig(save_path, dpi=self.config.dpi)
            self.logger.info(f"图表已保存: {save_path}")

        self.plt.close()

    def generate_dashboard(
        self,
        experiment_data: Dict[str, Any],
        save_path: str
    ):
        """
        生成综合仪表板

        Args:
            experiment_data: 实验数据
            save_path: 保存路径
        """
        if self.plt is None:
            return

        fig = self.plt.figure(figsize=(15, 10))

        # 总布局：2x2网格
        ax1 = self.plt.subplot(2, 2, 1)
        ax2 = self.plt.subplot(2, 2, 2)
        ax3 = self.plt.subplot(2, 2, 3)
        ax4 = self.plt.subplot(2, 2, 4)

        # 1. 体积优化效果
        if "results" in experiment_data:
            results = experiment_data["results"]
            programs = list(results.keys())
            size_reductions = [results[p].get("size_reduction_percent", 0) for p in programs]

            ax1.bar(programs, size_reductions, color=self.sns.color_palette())
            ax1.set_title('体积优化效果')
            ax1.set_ylabel('减小 (%)')
            ax1.tick_params(axis='x', rotation=45)

        # 2. 性能变化
        if "results" in experiment_data:
            results = experiment_data["results"]
            programs = list(results.keys())
            perf_changes = [results[p].get("execution_time_change_percent", 0) for p in programs]

            colors = ['green' if c < 0 else 'red' for c in perf_changes]
            ax2.bar(programs, perf_changes, color=colors)
            ax2.set_title('性能变化')
            ax2.set_ylabel('变化 (%)')
            ax2.axhline(y=0, color='black', linestyle='--', alpha=0.5)
            ax2.tick_params(axis='x', rotation=45)

        # 3. 搜索历史
        if "search_history" in experiment_data:
            history = experiment_data["search_history"]
            iterations = range(len(history))
            values = [h.get("value", 0) for h in history]

            ax3.plot(iterations, values, 'b-', alpha=0.6)
            ax3.fill_between(iterations, values, alpha=0.3)
            ax3.set_title('搜索历史')
            ax3.set_xlabel('迭代')
            ax3.set_ylabel('优化值')

        # 4. 统计摘要
        ax4.axis('off')

        if "summary" in experiment_data:
            summary = experiment_data["summary"]
            summary_text = f"""
            实验摘要
            =============

            处理程序数: {summary.get('programs_processed', 'N/A')}
            总迭代次数: {summary.get('total_iterations', 'N/A')}
            平均体积减小: {summary.get('avg_size_reduction', 'N/A'):.2f}%
            平均性能变化: {summary.get('avg_perf_change', 'N/A'):+.2f}%
            约束满足率: {summary.get('constraint_pass_rate', 'N/A'):.1%}
            总运行时间: {summary.get('total_time', 'N/A'):.2f}s
            """

            ax4.text(0.1, 0.9, summary_text, transform=ax4.transAxes,
                    fontsize=10, verticalalignment='top', fontfamily='monospace')

        self.plt.tight_layout()
        self.plt.savefig(save_path, dpi=self.config.dpi)
        self.logger.info(f"仪表板已保存: {save_path}")
        self.plt.close()

    def export_visualization_data(
        self,
        data: Dict[str, Any],
        save_path: str
    ):
        """
        导出可视化数据

        Args:
            data: 可视化数据
            save_path: 保存路径
        """
        with open(save_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        self.logger.info(f"可视化数据已导出: {save_path}")
