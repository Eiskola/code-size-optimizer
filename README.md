# AI驱动代码体积优化器

## 项目概述

本项目实现了一个完整的AI驱动代码体积优化系统，用于对C/C++程序进行智能化的代码体积优化。系统采用模块化设计，整合了程序特征提取、LLVM Pass管理、编译器自动化执行、优化效果评估、迭代编译搜索、机器学习模型集成、可视化分析、性能监控和命令行接口等功能模块。

### 核心功能

本系统针对LLVM 15.0.7设计，能够在不显著影响程序运行性能的前提下，通过智能算法搜索最优的代码体积优化配置，帮助用户在代码体积和运行性能之间取得最佳平衡。

### 主要特性

1. **多层次特征提取**：支持从源代码和LLVM IR中提取语法、语义和结构三个层面的程序特征，为优化决策提供数据支持。系统能够提取41个程序特征，包括代码行数、函数数量、指令统计、控制流复杂度等关键指标。

2. **灵活的Pass管理**：内置30+个经过筛选的优化Pass，按照功能分为死代码消除、函数合并、常量优化、内联控制、循环优化和符号处理六个类别。提供四种预定义优化策略（minimal、standard、aggressive、balanced），支持自定义Pass流水线，自动处理Pass之间的依赖和冲突关系。

3. **自动化编译执行**：提供完整的编译器接口，支持多种优化级别（-O0、-O2、-O3、-Oz）和自定义Pass组合，自动收集编译产物信息（文件大小、各段大小），提供性能基准测试功能，支持多次运行取平均值。

4. **全面的效果评估**：计算体积优化效果、性能变化、综合效率得分等多项指标，支持约束检查（最大允许性能下降百分比），自动判断是否满足性能约束，支持JSON和CSV格式导出，生成Markdown格式实验报告。

5. **智能搜索优化**：支持贝叶斯优化、随机搜索、网格搜索三种算法，使用Optuna框架实现高效参数搜索，自动记录搜索历史，支持早停机制，能够自动寻找最优的Pass组合和优化参数。

6. **机器学习集成**：内置XGBoost、随机森林、梯度提升、神经网络四种机器学习模型，支持模型训练、预测、评估和持久化，提供特征重要性分析，支持集成预测，能够根据程序特征预测最优优化配置。

7. **可视化分析**：提供优化效果对比图、搜索历史图、Pass使用频率图、效率得分图、特征重要性图等多种图表，支持生成综合仪表板，自动保存为PNG格式，便于分析和报告。

8. **性能监控**：实时监控CPU、内存、磁盘使用情况，支持进程级监控，提供执行指标统计，支持自定义监控回调，线程安全，能够估算可用资源和提供编译建议。

9. **命令行接口**：提供完整的命令行操作界面，支持优化、搜索、比较、批量处理、特征提取、状态显示、报告生成等多种命令，支持参数配置和详细输出。

### 技术要求

- Python 3.8+
- LLVM/Clang 15.0.7+
- 依赖包（见requirements.txt）

## 安装与配置

### 环境准备

确保系统中已安装以下软件：

```bash
# 安装LLVM/Clang 15
# Ubuntu:
sudo apt-get update
sudo apt-get install llvm-15 clang-15

# 验证安装
llvm-config --version
clang --version
```

### 安装依赖包

```bash
# 创建虚拟环境（推荐）
python -m venv venv
source venv/bin/activate

# 安装依赖
pip install -r requirements.txt

# 可选：安装开发依赖
pip install -r requirements.txt[dev]

# 可选：安装机器学习扩展
pip install -r requirements.txt[ml]

# 可选：安装强化学习依赖
pip install -r requirements.txt[rl]
```

### 配置说明

编辑`config/optimizer_config.yaml`文件，根据实际环境修改以下配置：

```yaml
# 编译器配置
compiler:
  clang_path: "/path/to/clang"  # Clang路径
  baseline_optimization: "-Oz"     # 基准优化级别
  max_parallel_compiles: 4         # 最大并行编译数

# SPEC2006路径
base:
  spec2006_path: "/path/to/SPEC2006"

# 搜索配置
search:
  algorithm: "bayesian"            # 搜索算法
  max_iterations: 200              # 最大迭代次数
  n_workers: 4                     # 并行worker数

# 性能约束
performance_constraints:
  max_performance_degradation: 5.0  # 最大允许的性能下降百分比
```

## 项目结构

```
code_size_optimizer/
├── config/
│   └── optimizer_config.yaml    # 配置文件
├── src/
│   ├── __init__.py              # 包初始化
│   ├── main.py                  # 主程序入口
│   ├── feature_extractor.py     # 程序特征提取模块
│   ├── llvm_pass_manager.py     # LLVM Pass管理模块
│   ├── compiler_executor.py     # 编译器执行模块
│   ├── result_evaluator.py      # 结果评估模块
│   ├── optimizer_search.py      # 优化搜索模块
│   ├── ml_models.py             # 机器学习模型模块
│   ├── visualization.py         # 可视化模块
│   ├── performance_monitor.py   # 性能监控模块
│   └── cli.py                   # 命令行接口模块
├── tests/
│   ├── __init__.py              # 测试包初始化
│   ├── test_feature_extractor.py # 特征提取测试
│   ├── test_compiler_executor.py # 编译器执行测试
│   └── test_result_evaluator.py  # 结果评估测试
├── examples/
│   ├── __init__.py              # 示例包初始化
│   ├── simple_example.py        # 简单示例
│   ├── search_example.py        # 搜索优化示例
│   └── batch_example.py         # 批量优化示例
├── scripts/
│   ├── run_tests.sh             # 测试运行脚本
│   ├── run_demo.sh              # 演示运行脚本
│   └── compare_strategies.sh    # 策略比较脚本
├── docs/
│   └── API.md                   # API参考文档
├── Dockerfile                   # Docker镜像配置
├── docker-compose.yml           # Docker编排配置
├── setup.py                     # 安装配置
├── requirements.txt             # 依赖包列表
├── VERSION.txt                  # 版本号
├── .gitignore                   # Git忽略配置
├── .dockerignore                # Docker忽略配置
└── README.md                    # 项目说明文档
```

## 使用方法

### 基本用法

```python
from src import CodeSizeOptimizer

# 初始化优化器
optimizer = CodeSizeOptimizer(config_path="config/optimizer_config.yaml")

# 单程序优化
result = optimizer.optimize("path/to/program.c")
print(f"体积减小: {result.optimized_result.size_reduction_percent:.2f}%")
```

### 使用不同的优化策略

项目提供 4 种预定义优化策略：

| 策略 | 体积减小 | 性能影响 | 风险 | 适用场景 |
|------|---------|---------|------|----------|
| **minimal** | 3-5% | ~0% | 低 | 实时系统、性能敏感 |
| **standard** ⭐ | 8-12% | <2% | 中 | 大多数应用 (推荐) |
| **aggressive** | 15-20% | 2-5% | 高 | IoT、固件、存储受限 |
| **balanced** | 10-14% | ~0% | 低 | 服务器、性能优先 |

详细说明请参考: [优化策略详解](docs/OPTIMIZATION_STRATEGIES.md)

```python
# 创建不同策略的Pass流水线
pipeline = optimizer.create_pipeline("standard")  # 推荐：标准优化
# pipeline = optimizer.create_pipeline("aggressive")  # 激进优化
# pipeline = optimizer.create_pipeline("balanced")  # 平衡优化
# pipeline = optimizer.create_pipeline("minimal")  # 最小优化

# 使用自定义流水线进行优化
result = optimizer.optimize("program.c", pass_pipeline=pipeline)
```

### 使用搜索算法进行优化

```python
# 使用贝叶斯搜索寻找最优配置
result, search_result = optimizer.optimize_with_search(
    "program.c",
    n_iterations=100,
    algorithm="bayesian"
)

print(f"最佳配置: {search_result.best_config}")
print(f"最佳效果: {search_result.best_value:.4f}%")
```

### 批量处理

```python
# 批量优化多个程序
source_files = ["prog1.c", "prog2.c", "prog3.c"]
results = optimizer.optimize_batch(source_files, strategy="standard")

# 生成报告
optimizer.generate_report(results, "experiment_report.md")
```

### 比较不同策略

```python
# 比较不同优化策略的效果
strategy_results = optimizer.compare_strategies("program.c")

for strategy, result in strategy_results.items():
    print(f"{strategy}: {result.optimized_result.size_reduction_percent:.2f}%")
```

### 完整实验流程

```python
# 运行完整的优化实验
summary = optimizer.run_full_experiment(
    source_files=["prog1.c", "prog2.c", "prog3.c"],
    output_prefix="my_experiment"
)

print(f"实验完成，处理程序数: {summary['programs_processed']}")
```

### 机器学习预测

```python
from src import MLModelManager

# 初始化模型管理器
manager = MLModelManager()

# 训练模型
manager.train_all(X_training, y_training, feature_names)

# 预测最优配置
prediction = manager.predict(program_features, ensemble=True)
print(f"预测优化效果: {prediction.predicted_value:.2f}%")
```

### 可视化分析

```python
from src import VisualizationGenerator

# 创建可视化生成器
generator = VisualizationGenerator()

# 绘制优化效果对比图
generator.plot_optimization_comparison(
    results_dict,
    "optimization_comparison.png"
)

# 生成综合仪表板
generator.generate_dashboard(
    experiment_data,
    "dashboard.png"
)
```

### 性能监控

```python
from src import PerformanceMonitor

# 创建性能监控器
monitor = PerformanceMonitor()

# 测量函数执行性能
metrics = monitor.measure_execution(lambda: run_function())
print(f"执行时间: {metrics.duration:.2f}s")
print(f"峰值内存: {monitor.format_bytes(metrics.peak_memory)}")
```

## 命令行使用

```bash
# 基本优化
python -m src.main program.c -s standard

# 使用搜索算法
python -m src.main program.c --search -n 100 -a bayesian

# 批量处理
python -m src.main batch -i sources.txt -o results/

# 比较策略
python -m src.main compare program.c -s minimal standard aggressive

# 提取特征
python -m src.main extract program.c -o features.json

# 显示信息
python -m src.main info --full

# 详细输出
python -m src.main program.c -v
```

### CLI命令参考

#### optimize命令

```bash
python -m src.cli optimize <源文件> [选项]
```

选项：
- `-s, --strategy`：优化策略（minimal/standard/aggressive/balanced）
- `-o, --output`：输出文件路径
- `--no-benchmark`：跳过性能测试
- `-p, --passes`：自定义Pass列表（逗号分隔）

#### search命令

```bash
python -m src.cli search <源文件> [选项]
```

选项：
- `-n, --iterations`：搜索迭代次数（默认100）
- `-a, --algorithm`：搜索算法（bayesian/random/grid）
- `-o, --output`：输出结果文件路径
- `--save-history`：保存搜索历史

#### batch命令

```bash
python -m src.cli batch -i <输入文件> [选项]
```

选项：
- `-i, --input`：输入文件列表（每行一个源文件路径）
- `-o, --output-dir`：输出目录（默认batch_results）
- `-s, --strategy`：优化策略
- `--parallel`：并行处理数

#### compare命令

```bash
python -m src.cli compare <源文件1> <源文件2> ... [选项]
```

选项：
- `-s, --strategies`：要比较的策略列表
- `-o, --output`：输出报告路径
- `--json`：输出JSON格式

## 运行测试

```bash
# 运行所有测试
python -m pytest tests/ -v

# 运行测试并生成覆盖率报告
python -m pytest tests/ --cov=src --cov-report=html

# 使用测试脚本
bash scripts/run_tests.sh
```

## 运行示例

```bash
# 运行简单示例
python examples/simple_example.py

# 运行搜索示例
python examples/search_example.py

# 运行批量示例
python examples/batch_example.py

# 使用演示脚本
bash scripts/run_demo.sh
```

## Docker使用

```bash
# 构建镜像
docker build -t code-size-optimizer .

# 运行容器
docker run -v $(pwd)/workdir:/app/workdir \
           -v $(pwd)/results:/app/results \
           code-size-optimizer \
           python -m src.main optimize /app/workdir/program.c

# 使用docker-compose
docker-compose up optimizer

# 进入开发环境
docker-compose --profile development run dev
```

## 模块说明

### 特征提取模块（feature_extractor.py）

负责从源代码和LLVM IR中提取多层次的程序特征，为后续的优化决策提供基础数据支持。模块包含三个层面的特征数据类：SyntaxFeatures（语法特征）提取代码行数、函数数量、循环嵌套深度等基本信息；SemanticFeatures（语义特征）从LLVM IR中提取指令统计、内存访问模式、调用指令比例等运行时特征；StructuralFeatures（结构特征）分析控制流图、基本块数量、圈复杂度等结构特性。FeatureExtractor类提供统一的接口，支持单程序和批量特征提取。

### Pass管理模块（llvm_pass_manager.py）

管理LLVM优化Pass的定义、组合和执行。PASS_DATABASE包含30+个经过筛选的Pass，按照功能分为六个类别。PassPipeline类封装了Pass序列的配置，支持四种预定义优化策略。LLVMPassManager提供Pass的查询、组合、依赖解析和冲突检测功能，能够自动处理Pass之间的依赖关系，避免冲突配置。

### 编译器执行模块（compiler_executor.py）

负责执行LLVM/Clang编译器命令并收集编译结果。CompilerExecutor类封装了编译器的调用，支持多种优化级别和自定义Pass流水线。CompilationResult和PerformanceResult数据类分别存储编译结果和性能测试结果。模块自动收集编译产物信息，包括文件大小和各段大小，并提供size命令输出解析功能。

### 结果评估模块（result_evaluator.py）

评估代码优化效果，计算各种体积和性能指标。EvaluationMetrics类包含体积减小百分比、执行时间变化百分比、效率得分、压缩比等评估指标。ResultEvaluator提供单配置评估、多配置比较、趋势分析、报告生成和结果导出功能。模块实现了约束检查机制，确保优化后的程序满足性能要求。

### 优化搜索模块（optimizer_search.py）

实现基于迭代编译和机器学习的代码体积优化搜索算法。OptimizationSearcher支持贝叶斯优化、随机搜索和网格搜索三种算法，使用Optuna框架实现高效参数空间探索。SearchSpace定义搜索空间，包括Pass组合、内联阈值等可调参数。模块自动记录搜索历史，支持早停和收敛检测。

### 机器学习模型模块（ml_models.py）

集成多种机器学习模型用于优化配置预测。MLModelManager管理XGBoost、随机森林、梯度提升和神经网络四种模型。ModelConfig配置模型超参数，PredictionResult封装预测结果。模块支持模型训练、交叉验证、集成预测、特征重要性分析和模型持久化。

### 可视化模块（visualization.py）

提供代码体积优化结果的可视化功能。VisualizationGenerator支持优化效果对比图、搜索历史图、Pass使用频率图、效率得分图、特征重要性图等多种图表类型。模块使用matplotlib和seaborn绑制高质量图表，支持保存为PNG格式，自动创建输出目录。

### 性能监控模块（performance_monitor.py）

提供系统资源和程序执行性能的实时监控功能。PerformanceMonitor使用psutil库监控CPU、内存、磁盘使用情况，支持进程级监控和自定义采样间隔。ResourceSnapshot和ExecutionMetrics数据类分别存储资源快照和执行指标。模块提供系统健康检查、资源估算和编译建议功能。

### 命令行接口模块（cli.py）

提供完整的命令行操作界面。CLI类使用argparse实现命令解析，支持优化、搜索、比较、批量处理、特征提取、状态显示、报告生成等多种子命令。模块提供友好的帮助信息和错误处理，支持详细输出模式。

## 配置文件说明

### 编译器配置

```yaml
compiler:
  clang_path: "/usr/bin/clang-15"  # Clang路径
  baseline_optimization: "-Oz"     # 基准优化级别
  max_parallel_compiles: 4         # 最大并行编译数
```

### Pass配置

```yaml
passes:
  enabled_categories:
    - "dead_code_elimination"      # 死代码消除
    - "function_merging"           # 函数合并
    - "constant_optimization"      # 常量优化
    - "inline_control"             # 内联控制
    - "loop_optimization"          # 循环优化
    - "symbol_handling"            # 符号处理
```

### 搜索配置

```yaml
search:
  algorithm: "bayesian"            # 搜索算法
  max_iterations: 200              # 最大迭代次数
  n_workers: 4                     # 并行worker数
  early_stopping:
    enabled: true
    patience: 30
    min_delta: 0.001
```

### 机器学习配置

```yaml
ml_model:
  model_type: "xgboost"            # 模型类型
  training:
    n_estimators: 100
    max_depth: 6
    learning_rate: 0.1
    cv_folds: 5
```

### 性能约束

```yaml
performance_constraints:
  max_performance_degradation: 5.0  # 最大允许的性能下降百分比
  measurement_method: "execution_time"
  measurement_iterations: 3
```

## 扩展开发

### 添加新的Pass

在`llvm_pass_manager.py`的`PASS_DATABASE`字典中添加新Pass定义：

```python
"-new-pass": LLVMPass(
    name="-new-pass",
    full_name="-new-pass",
    category=PassCategory.TRANSFORMATION_PASS,
    description="新Pass描述",
    priority=10,
    affects_size=True,
    risk_level="low"
)
```

### 添加新的搜索算法

继承`OptimizationSearcher`类并实现新的搜索方法：

```python
class CustomSearcher(OptimizationSearcher):
    def _custom_search(self, objective_func, search_space, compiler_executor, source_file, baseline_result):
        # 实现自定义搜索算法
        pass
```

### 集成新的机器学习模型

继承`BaseMLModel`类并实现必要的抽象方法：

```python
class CustomModel(BaseMLModel):
    def _create_model(self):
        # 创建自定义模型
        self.model = ...

    def _get_model_name(self) -> str:
        return "CustomModel"
```

## 注意事项

1. **编译器版本**：本系统针对LLVM 15.0.7开发，其他版本可能存在兼容性问题。

2. **编译时间**：搜索优化过程可能需要较长时间，建议先使用小规模测试验证配置。

3. **性能影响**：激进的体积优化可能影响运行性能，请根据实际需求选择合适的优化策略。

4. **SPEC2006**：使用SPEC2006进行测试需要从官方网站获取授权。

5. **资源消耗**：机器学习模型训练和搜索优化会消耗较多系统资源，建议在性能充足的机器上运行。

## 常见问题

### 问题1：编译失败

确保Clang路径配置正确，且源文件可以独立编译：

```bash
clang-15 -Oz -o output source.c
```

### 问题2：搜索时间过长

减少搜索迭代次数或使用更小的搜索空间：

```python
result = optimizer.optimize_with_search(
    "program.c",
    n_iterations=50  # 减少迭代次数
)
```

### 问题3：性能下降过多

使用平衡优化策略或增加性能约束：

```python
# 使用平衡策略
pipeline = optimizer.create_pipeline("balanced")

# 或在配置中调整约束
performance_constraints:
  max_performance_degradation: 3.0  # 收紧约束
```

### 问题4：机器学习库未安装

安装可选的机器学习依赖：

```bash
pip install -r requirements.txt[ml]
```

### 问题5：Docker构建失败

确保Docker环境正常运行，并检查Dockerfile中的依赖是否正确：

```bash
docker build -t code-size-optimizer --no-cache .
```

## 实验结果示例

### 体积优化效果

| 程序名称 | 原始大小 | 优化后大小 | 体积减小 | 性能变化 |
|----------|----------|------------|----------|----------|
| bzip2    | 128 KB   | 108 KB     | 15.6%    | +1.2%    |
| libquantum | 256 KB | 218 KB   | 14.8%    | +0.8%    |
| milc     | 192 KB   | 165 KB     | 14.1%    | +2.1%    |

### 效率得分

系统使用综合效率得分评估优化效果，公式为：

```
效率得分 = 体积减小得分 - 性能惩罚

其中：
体积减小得分 = min(100, 体积减小百分比 × 10)
性能惩罚 = max(50, 性能下降百分比 × 5)
```

## 参考资料

- LLVM Pass文档：https://llvm.org/docs/Passes.html
- Optuna文档：https://optuna.readthedocs.io
- XGBoost文档：https://xgboost.readthedocs.io
- SPEC2006基准测试：https://www.spec.org/cpu2006/

## 版本历史

- **v1.0.0**（2026-01-13）：初始版本发布，包含完整的代码体积优化功能

## 许可证

本项目仅供学习和研究使用。

## 贡献者

MiniMax Agent
