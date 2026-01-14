# -*- coding: utf-8 -*-
"""
AI驱动代码体积优化器
AI-Driven Code Size Optimizer

本项目实现了一个完整的AI驱动代码体积优化系统，用于对C/C++程序进行智能化的代码体积优化。

主要功能：
1. 程序特征提取：从源代码和LLVM IR中提取多层次程序特征
2. LLVM Pass管理：管理和组合多种LLVM优化Pass
3. 编译器执行：自动化执行编译过程并收集结果
4. 结果评估：计算代码体积和性能指标
5. 优化搜索：使用贝叶斯优化等算法搜索最优优化配置
6. 机器学习集成：支持XGBoost、随机森林等ML模型
7. 可视化：生成优化效果图表和报告
8. 性能监控：实时监控系统资源使用情况
9. 命令行接口：提供便捷的命令行操作方式

模块结构：
- feature_extractor：程序特征提取
- llvm_pass_manager：LLVM Pass管理
- compiler_executor：编译器执行
- result_evaluator：结果评估
- optimizer_search：优化搜索
- ml_models：机器学习模型
- visualization：可视化
- performance_monitor：性能监控
- cli：命令行接口

使用示例：
    from src import CodeSizeOptimizer

    optimizer = CodeSizeOptimizer(config_path="config/optimizer_config.yaml")
    result = optimizer.optimize("path/to/program.c")
    print(f"体积减小: {result.optimized_result.size_reduction_percent:.2f}%")

安装方法：
    pip install -e .

依赖要求：
    - Python 3.8+
    - LLVM/Clang 15+
    - numpy, scipy, scikit-learn
    - xgboost, optuna
"""

import os

def check_optional_dependency(package: str) -> bool:
    """检查可选依赖是否可用"""
    try:
        __import__(package.replace("-", "_"))
        return True
    except ImportError:
        return False

__version__ = "1.0.0"
__author__ = "MiniMax Agent"

# 导入主要类和函数
from .feature_extractor import (
    FeatureExtractor,
    ProgramFeatures,
    SyntaxFeatures,
    SemanticFeatures,
    StructuralFeatures
)

from .llvm_pass_manager import (
    LLVMPassManager,
    LLVMPass,
    PassPipeline,
    PassCategory
)

from .pass_discovery import (
    PassDiscovery,
    PassInfo
)

from .compiler_executor import (
    CompilerExecutor,
    CompilationResult,
    PerformanceResult,
    OptimizationLevel
)

from .result_evaluator import (
    ResultEvaluator,
    EvaluationMetrics,
    ExperimentResult
)

# 可选依赖的条件导入
try:
    from .optimizer_search import (
        OptimizationSearcher,
        SearchResult,
        SearchSpace,
        SearchAlgorithm
    )
except ImportError:
    OptimizationSearcher = None
    SearchResult = None
    SearchSpace = None
    SearchAlgorithm = None

try:
    from .ml_models import (
        MLModelManager,
        ModelConfig,
        PredictionResult,
        XGBoostModel,
        RandomForestModel,
        GradientBoostingModel,
        NeuralNetworkModel
    )
except ImportError:
    MLModelManager = None
    ModelConfig = None
    PredictionResult = None
    XGBoostModel = None
    RandomForestModel = None
    GradientBoostingModel = None
    NeuralNetworkModel = None

try:
    from .visualization import (
        VisualizationGenerator,
        VisualizationConfig
    )
except ImportError:
    VisualizationGenerator = None
    VisualizationConfig = None

try:
    from .performance_monitor import (
        PerformanceMonitor,
        ResourceSnapshot,
        ExecutionMetrics
    )
except ImportError:
    PerformanceMonitor = None
    ResourceSnapshot = None
    ExecutionMetrics = None

from .cli import CLI

try:
    from .main import CodeSizeOptimizer, OptimizationConfig
except ImportError:
    CodeSizeOptimizer = None
    OptimizationConfig = None

# 定义公开API
__all__ = [
    # 版本和作者
    "__version__",
    "__author__",

    # 特征提取
    "FeatureExtractor",
    "ProgramFeatures",
    "SyntaxFeatures",
    "SemanticFeatures",
    "StructuralFeatures",

    # Pass管理
    "LLVMPassManager",
    "LLVMPass",
    "PassPipeline",
    "PassCategory",
    "PassDiscovery",
    "PassInfo",

    # 编译器执行
    "CompilerExecutor",
    "CompilationResult",
    "PerformanceResult",
    "OptimizationLevel",

    # 结果评估
    "ResultEvaluator",
    "EvaluationMetrics",
    "ExperimentResult",

    # 优化搜索
    "OptimizationSearcher",
    "SearchResult",
    "SearchSpace",
    "SearchAlgorithm",

    # 机器学习
    "MLModelManager",
    "ModelConfig",
    "PredictionResult",
    "XGBoostModel",
    "RandomForestModel",
    "GradientBoostingModel",
    "NeuralNetworkModel",

    # 可视化
    "VisualizationGenerator",
    "VisualizationConfig",

    # 性能监控
    "PerformanceMonitor",
    "ResourceSnapshot",
    "ExecutionMetrics",

    # CLI
    "CLI",

    # 主程序
    "CodeSizeOptimizer",
    "OptimizationConfig"
]


def get_version() -> str:
    """获取版本号"""
    return __version__


def check_dependencies() -> dict:
    """检查依赖是否安装"""
    dependencies = {
        "numpy": False,
        "scipy": False,
        "scikit-learn": False,
        "xgboost": False,
        "optuna": False,
        "pyyaml": False,
        "matplotlib": False,
        "psutil": False
    }

    for package in dependencies:
        try:
            __import__(package.replace("-", "_"))
            dependencies[package] = True
        except ImportError:
            pass

    return dependencies


def print_info():
    """打印系统信息"""
    import sys

    print("=" * 60)
    print("AI驱动代码体积优化器信息")
    print("=" * 60)
    print(f"版本: {__version__}")
    print(f"Python版本: {sys.version}")
    print(f"工作目录: {os.getcwd()}")

    deps = check_dependencies()
    print("\n依赖检查:")
    for package, installed in deps.items():
        status = "✓" if installed else "✗"
        print(f"  {status} {package}")

    print("=" * 60)
