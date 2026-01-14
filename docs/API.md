# API参考文档

本文档提供了AI驱动代码体积优化器的完整API参考。

## 目录

1. [主程序](#1-主程序)
2. [特征提取](#2-特征提取)
3. [Pass管理](#3-pass管理)
4. [编译器执行](#4-编译器执行)
5. [结果评估](#5-结果评估)
6. [优化搜索](#6-优化搜索)
7. [机器学习](#7-机器学习)
8. [可视化](#8-可视化)
9. [性能监控](#9-性能监控)
10. [命令行接口](#10-命令行接口)

---

## 1. 主程序

### CodeSizeOptimizer

```python
from src import CodeSizeOptimizer

optimizer = CodeSizeOptimizer(config_path, clang_path)
```

#### 初始化参数

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| config_path | str | None | 配置文件路径 |
| clang_path | str | "clang" | Clang编译器路径 |

#### 主要方法

##### `extract_features(source_file: str) -> ProgramFeatures`

提取程序特征。

**参数：**
- `source_file`：源文件路径

**返回值：** `ProgramFeatures`对象，包含程序的各类特征

##### `compile_baseline(source_file: str, optimization_levels: List[str]) -> Dict[str, CompilationResult]`

编译基准版本。

**参数：**
- `source_file`：源文件路径
- `optimization_levels`：优化级别列表

**返回值：** 编译结果字典

##### `optimize(source_file: str, pass_pipeline: PassPipeline, optimization_level: str, run_benchmark: bool, input_data: str) -> ExperimentResult`

执行代码体积优化。

**参数：**
- `source_file`：源文件路径
- `pass_pipeline`：Pass流水线配置
- `optimization_level`：基础优化级别
- `run_benchmark`：是否运行性能测试
- `input_data`：性能测试输入数据

**返回值：** `ExperimentResult`对象

##### `optimize_with_search(source_file: str, n_iterations: int, algorithm: str) -> Tuple[ExperimentResult, SearchResult]`

使用搜索算法进行优化。

**参数：**
- `source_file`：源文件路径
- `n_iterations`：搜索迭代次数
- `algorithm`：搜索算法

**返回值：** 元组(最佳实验结果, 搜索结果)

##### `optimize_batch(source_files: List[str], pipeline_strategy: str, parallel: bool) -> List[ExperimentResult]`

批量优化多个程序。

**参数：**
- `source_files`：源文件列表
- `pipeline_strategy`：优化策略
- `parallel`：是否并行处理

**返回值：** 实验结果列表

##### `compare_strategies(source_file: str, strategies: List[str]) -> Dict[str, ExperimentResult]`

比较不同优化策略的效果。

**参数：**
- `source_file`：源文件路径
- `strategies`：策略列表

**返回值：** 策略名称到实验结果的字典

##### `generate_report(results: List[ExperimentResult], output_path: str, format: str)`

生成实验报告。

##### `export_results(results: List[ExperimentResult], output_path: str, format: str)`

导出实验结果。

---

## 2. 特征提取

### FeatureExtractor

```python
from src import FeatureExtractor

extractor = FeatureExtractor(config)
features = extractor.extract_from_source(source_file)
```

#### 主要方法

##### `extract_from_source(source_path: str) -> ProgramFeatures`

从源代码提取特征。

##### `extract_from_ir(ir_path: str) -> ProgramFeatures`

从LLVM IR提取特征。

##### `extract_batch(source_paths: List[str]) -> List[ProgramFeatures]`

批量提取特征。

##### `compute_feature_statistics(features_list: List[ProgramFeatures]) -> Dict[str, Any]`

计算特征统计信息。

### ProgramFeatures

程序特征数据类，包含三个层面的特征：

- `syntax`：语法特征（`SyntaxFeatures`）
- `semantic`：语义特征（`SemanticFeatures`）
- `structural`：结构特征（`StructuralFeatures`）

#### 语法特征（SyntaxFeatures）

| 属性 | 类型 | 说明 |
|------|------|------|
| source_lines | int | 源代码总行数 |
| code_lines | int | 代码行数 |
| comment_lines | int | 注释行数 |
| function_count | int | 函数总数 |
| avg_function_length | float | 平均函数长度 |
| total_variables | int | 变量总数 |
| total_branches | int | 分支语句数 |
| total_loops | int | 循环语句数 |
| nested_loop_max_depth | int | 最大循环嵌套深度 |

#### 语义特征（SemanticFeatures）

| 属性 | 类型 | 说明 |
|------|------|------|
| total_instructions | int | 总指令数 |
| branch_instructions | int | 分支指令数 |
| load_instructions | int | 加载指令数 |
| store_instructions | int | 存储指令数 |
| call_instructions | int | 调用指令数 |
| memory_access_ratio | float | 内存访问比例 |

#### 结构特征（StructuralFeatures）

| 属性 | 类型 | 说明 |
|------|------|------|
| basic_block_count | int | 基本块数量 |
| control_flow_edges | int | 控制流边数 |
| cyclomatic_complexity | float | 圈复杂度 |
| public_functions | int | 公共函数数 |
| static_functions | int | 静态函数数 |

---

## 3. Pass管理

### LLVMPassManager

```python
from src import LLVMPassManager

manager = LLVMPassManager(config)
pipeline = manager.create_size_optimization_pipeline("standard")
```

#### 主要方法

##### `create_size_optimization_pipeline(strategy: str) -> PassPipeline`

创建代码体积优化Pass流水线。

**参数：**
- `strategy`：优化策略，可选值：
  - `"minimal"`：最小优化
  - `"standard"`：标准优化
  - `"aggressive"`：激进优化
  - `"balanced"`：平衡优化

##### `create_pipeline(pass_list: List[str], optimization_level: str) -> PassPipeline`

创建自定义Pass流水线。

##### `get_passes_by_category(category: PassCategory) -> List[LLVMPass]`

按类别获取Pass列表。

##### `check_conflicts(pass_list: List[str]) -> List[Tuple[str, str]]`

检查Pass冲突。

##### `resolve_dependencies(pass_list: List[str]) -> List[str]`

解析Pass依赖。

### PassCategory

Pass类别枚举：

```python
from src import PassCategory

PassCategory.DEAD_CODE_ELIMINATION    # 死代码消除
PassCategory.FUNCTION_MERGING         # 函数合并
PassCategory.CONSTANT_OPTIMIZATION    # 常量优化
PassCategory.INLINE_CONTROL           # 内联控制
PassCategory.LOOP_OPTIMIZATION        # 循环优化
PassCategory.SYMBOL_HANDLING          # 符号处理
```

---

## 4. 编译器执行

### CompilerExecutor

```python
from src import CompilerExecutor

executor = CompilerExecutor(config)
result = executor.compile(source_file, optimization_level, output_file)
```

#### 主要方法

##### `compile(source_file: str, optimization_level: str, output_file: str, extra_flags: List[str], timeout: int) -> CompilationResult`

编译源文件。

##### `compile_with_passes(source_file: str, pass_pipeline: str, output_file: str, base_optimization: str, timeout: int) -> CompilationResult`

使用自定义Pass流水线编译。

##### `run_benchmark(executable_path: str, input_data: str, timeout: int, iterations: int) -> PerformanceResult`

运行性能基准测试。

##### `generate_baseline(source_files: List[str], output_dir: str, optimization_levels: List[str]) -> Dict[str, Dict[str, CompilationResult]]`

生成基准测试数据。

### CompilationResult

编译结果数据类：

| 属性 | 类型 | 说明 |
|------|------|------|
| success | bool | 是否成功 |
| output_file | str | 输出文件路径 |
| compilation_time | float | 编译时间 |
| file_size | int | 文件大小 |
| text_section_size | int | .text段大小 |
| data_section_size | int | .data段大小 |
| bss_section_size | int | .bss段大小 |

### OptimizationLevel

优化级别枚举：

```python
from src import OptimizationLevel

OptimizationLevel.O0   # 无优化
OptimizationLevel.O1   # 基本优化
OptimizationLevel.O2   # 标准优化
OptimizationLevel.O3   # 激进优化
OptimizationLevel.Oz   # 体积优化
OptimizationLevel.Os   # 平衡优化
```

---

## 5. 结果评估

### ResultEvaluator

```python
from src import ResultEvaluator

evaluator = ResultEvaluator(config)
metrics = evaluator.evaluate(baseline_size, optimized_size, baseline_time, optimized_time)
```

#### 主要方法

##### `evaluate(baseline_size: int, optimized_size: int, baseline_time: float, optimized_time: float, ...) -> EvaluationMetrics`

评估优化效果。

##### `compare_configurations(results: Dict[str, EvaluationMetrics]) -> Dict[str, Any]`

比较不同配置的效果。

##### `generate_report(experiment_results: List[ExperimentResult], output_path: str)`

生成实验报告。

##### `export_results(results: List[ExperimentResult], output_path: str, format: str)`

导出结果。

##### `analyze_trends(results: List[EvaluationMetrics]) -> Dict[str, Any]`

分析优化趋势。

### EvaluationMetrics

评估指标数据类：

| 属性 | 类型 | 说明 |
|------|------|------|
| size_reduction_percent | float | 体积减小百分比 |
| execution_time_change_percent | float | 执行时间变化百分比 |
| efficiency_score | float | 效率得分 |
| compression_ratio | float | 压缩比 |
| performance_preservation | float | 性能保持率 |
| passed_constraints | bool | 是否满足约束 |

---

## 6. 优化搜索

### OptimizationSearcher

```python
from src import OptimizationSearcher

searcher = OptimizationSearcher(config)
result = searcher.search(objective_func, search_space, compiler_executor, source_file, baseline_result)
```

#### 主要方法

##### `search(objective_func: Callable, search_space: SearchSpace, ...) -> SearchResult`

执行优化搜索。

##### `get_search_suggestions(n_suggestions: int) -> List[Dict[str, Any]]`

获取搜索建议。

##### `export_search_history(search_result: SearchResult, output_path: str)`

导出搜索历史。

##### `load_search_history(input_path: str) -> List[Dict]`

加载搜索历史。

### SearchAlgorithm

搜索算法枚举：

```python
from src import SearchAlgorithm

SearchAlgorithm.BAYESIAN   # 贝叶斯优化
SearchAlgorithm.RANDOM     # 随机搜索
SearchAlgorithm.GRID       # 网格搜索
SearchAlgorithm.GENETIC    # 遗传算法
```

---

## 7. 机器学习

### MLModelManager

```python
from src import MLModelManager

manager = MLModelManager(config)
manager.train_all(X, y, feature_names)
prediction = manager.predict(features)
```

#### 主要方法

##### `train_all(X: List[List[float]], y: List[float], feature_names: List[str]) -> Dict[str, Dict[str, float]]`

训练所有模型。

##### `train_ensemble(X: List[List[float]], y: List[float], feature_names: List[str]) -> Dict[str, float]`

训练集成模型。

##### `predict(features: List[float], model_name: str, ensemble: bool) -> PredictionResult`

进行预测。

##### `get_best_model(X: List[List[float]], y: List[float]) -> Tuple[str, BaseMLModel]`

获取最佳模型。

##### `compare_models(X: List[List[float]], y: List[float]) -> Dict[str, Dict[str, float]]`

比较所有模型。

##### `get_feature_importance(model_name: str) -> Dict[str, float]`

获取特征重要性。

### ModelConfig

模型配置数据类：

| 属性 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| model_type | str | "xgboost" | 模型类型 |
| n_estimators | int | 100 | 树数量 |
| max_depth | int | 6 | 最大深度 |
| learning_rate | float | 0.1 | 学习率 |
| cv_folds | int | 5 | 交叉验证折数 |

---

## 8. 可视化

### VisualizationGenerator

```python
from src import VisualizationGenerator

generator = VisualizationGenerator(config)
generator.plot_optimization_comparison(results, save_path)
```

#### 主要方法

##### `plot_optimization_comparison(results: Dict[str, Dict[str, float]], save_path: str)`

绘制优化效果对比图。

##### `plot_search_history(search_history: List[Dict], save_path: str)`

绘制搜索历史图。

##### `plot_pass_frequency(pass_usage: Dict[str, int], save_path: str)`

绘制Pass使用频率图。

##### `plot_efficiency_scores(results: Dict[str, Dict[str, float]], save_path: str)`

绘制效率得分对比图。

##### `plot_feature_importance(importance: Dict[str, float], save_path: str)`

绘制特征重要性图。

##### `generate_dashboard(experiment_data: Dict[str, Any], save_path: str)`

生成综合仪表板。

---

## 9. 性能监控

### PerformanceMonitor

```python
from src import PerformanceMonitor

monitor = PerformanceMonitor(sample_interval)
metrics = monitor.measure_execution(lambda: run_function())
```

#### 主要方法

##### `get_current_snapshot() -> ResourceSnapshot`

获取当前资源快照。

##### `get_process_snapshot(pid: int) -> Dict[str, Any]`

获取进程资源快照。

##### `measure_execution(func: Callable, timeout: float) -> ExecutionMetrics`

测量函数执行指标。

##### `monitor_process(pid: int, duration: float) -> List[Dict[str, Any]]`

监控指定进程。

##### `check_system_health() -> Dict[str, Any]`

检查系统健康状态。

##### `estimate_available_resources() -> Dict[str, float]`

估算可用资源。

##### `get_compilation_recommendations() -> Dict[str, Any]`

获取编译建议。

---

## 10. 命令行接口

### CLI使用

```bash
# 优化单个程序
python -m src.cli optimize program.c -s standard

# 搜索最优配置
python -m src.cli search program.c -n 100 -a bayesian

# 比较策略
python -m src.cli compare program.c -s minimal standard aggressive

# 批量处理
python -m src.cli batch -i sources.txt -o results/

# 提取特征
python -m src.cli extract program.c -o features.json

# 显示信息
python -m src.cli info --full

# 生成报告
python -m src.cli report results.json -o report.md
```

### 命令参数

#### optimize命令

| 参数 | 说明 |
|------|------|
| source | 源文件路径 |
| -s, --strategy | 优化策略 |
| -o, --output | 输出文件路径 |
| --no-benchmark | 跳过性能测试 |
| -p, --passes | 自定义Pass列表 |

#### search命令

| 参数 | 说明 |
|------|------|
| source | 源文件路径 |
| -n, --iterations | 搜索迭代次数 |
| -a, --algorithm | 搜索算法 |
| -o, --output | 输出结果文件路径 |
| --save-history | 保存搜索历史 |

---

## 错误处理

所有模块都包含完善的错误处理机制，主要异常类型包括：

- `FileNotFoundError`：文件不存在
- `ValueError`：参数值无效
- `RuntimeError`：运行时错误
- `TimeoutExpired`：操作超时

建议使用try-except块捕获异常：

```python
try:
    result = optimizer.optimize("program.c")
except Exception as e:
    print(f"优化失败: {e}")
```
