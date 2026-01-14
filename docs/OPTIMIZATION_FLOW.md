# 与 -Oz 优化级别进行比较的优化编译流程

## 📋 流程概述

本项目实现了一个**验证自定义 Pass Pipeline 优化效果**的编译流程。

### 🎯 核心思想

**基准编译**：使用纯 `-Oz` 优化级别（LLVM 标准的代码体积优化基准）

**优化编译**：使用 `-O0` 生成未优化的 IR，然后应用自定义 Pass Pipeline，最后用 `-Oz` 链接

**目标**：验证自定义 Pass Pipeline 是否能提供比纯 `-Oz` 更好的额外优化效果

### 💡 设计理念

为什么不在 `-Oz` 基础上继续优化？

❌ **错误做法**：`clang -Oz` → `opt [passes]` → `clang -Oz`
- 前端已经用 `-Oz` 深度优化过
- 中端 Pass 在已优化的 IR 上很难再有作为
- 额外 Pass 与 `-Oz` 内置优化高度重复

✅ **正确做法**：`clang -O0` → `opt [passes]` → `clang -Oz`
- 前端 `-O0` 保留完整的未优化 IR
- 中端自定义 Pass 有充分的优化空间
- 后端 `-Oz` 保证代码生成质量
- **LLVM 15.0.7 只提供中端 IR 上的自定义 Pass 能力**

---

## 🔄 完整优化流程

### 阶段 1️⃣：编译基准版本（Baseline）

**目标**：生成 `-Oz` 优化的基准可执行文件

```
源文件 (program.c)
    ↓
[clang -Oz -o baseline program.c]
    ↓
baseline 可执行文件
    ├─ file_size: 例如 16384 bytes
    └─ text_section_size: 例如 1496 bytes
```

**代码位置**：`src/main.py` - `optimize()` 方法

```python
baseline_result = self.compiler.compile(
    source_file,
    optimization_level,  # 默认 "-Oz"
    os.path.join(self.results_dir, f"{program_name}_baseline")
)
```

**关键点**：
- 使用 `-Oz` 作为基准（LLVM 最激进的体积优化）
- 收集文件大小和各段大小（.text, .data, .bss）
- 使用 Linux `size` 命令解析 ELF 文件

---

### 阶段 2️⃣：应用自定义 Pass 流水线

**目标**：从未优化的 IR 开始，通过自定义 Pass 实现优化

#### 步骤 2.1：生成未优化的 LLVM IR

```
源文件 (program.c)
    ↓
[clang -emit-llvm -c -O0 -o input.bc program.c]  ← 关键：使用 -O0
    ↓
未优化的 LLVM IR 字节码 (input.bc)
```

**代码位置**：`src/compiler_executor.py` - `compile_with_passes()` 方法

```python
# 第一阶段：生成LLVM IR（关键：使用-O0）
cmd_compile = [
    self.clang_path,
    "-emit-llvm",
    "-c",
    "-O0",  # 保留完整未优化的IR，让自定义Pass有优化空间
    "-o", ir_file,
    source_file
]
```

**关键点**：
- 使用 `-O0` 而不是 `-Oz`
- 保留完整的、未优化的 IR
- 为自定义 Pass 提供充分的优化空间

#### 步骤 2.2：运行 opt 工具应用 Pass

```
LLVM IR (input.bc)
    ↓
[opt -dce -bdce -globaldce -globalopt -mergefunc -strip-dead-prototypes -o optimized.bc input.bc]
    ↓
优化后的 LLVM IR (optimized.bc)
```

**Pass 流水线示例**（standard 策略）：
- `-dce`：死代码消除
- `-bdce`：位跟踪死代码消除
- `-globaldce`：全局死代码消除
- `-globalopt`：全局变量优化
- `-mergefunc`：合并相同函数
- `-strip-dead-prototypes`：删除未使用的函数声明

**代码位置**：`src/compiler_executor.py`

```python
# 第二阶段：使用opt运行Pass
opt_path = self.clang_path.replace("clang", "opt")
optimized_ir = os.path.join(temp_dir, "optimized.bc")
pass_list = pass_pipeline.strip().split()

# 标准化pass名称
normalized_passes = []
for p in pass_list:
    p_clean = p.lstrip("-")
    normalized_passes.append(p_clean)

# 使用legacy pass manager
legacy_passes = ["-" + p for p in normalized_passes]
cmd_opt = [opt_path] + legacy_passes + ["-o", optimized_ir, ir_file]
```

#### 步骤 2.3：链接生成最终可执行文件

```
优化后的 LLVM IR (optimized.bc)
    ↓
[clang -Oz -o optimized optimized.bc]  ← 关键：后端使用 -Oz
    ↓
optimized 可执行文件
    ├─ file_size: 例如 15000 bytes  (比 baseline 小)
    └─ text_section_size: 例如 1350 bytes
```

**代码位置**：`src/compiler_executor.py`

```python
# 第三阶段：链接生成最终可执行文件
cmd_link = [
    self.clang_path,
    "-Oz",  # 关键：后端使用-Oz保证代码生成质量
    "-o", output_file,
    optimized_ir
]
```

**关键点**：
- 后端使用 `-Oz` 保证代码生成质量
- 利用 `-Oz` 的后端优化能力
- 与基准版本保持后端一致性

---

### 阶段 3️⃣：评估优化效果

**目标**：对比基准版本和优化版本的体积差异

```
baseline_result.file_size = 16384 bytes
optimized_result.file_size = 16384 bytes
    ↓
[计算体积减小]
    ↓
size_reduction = baseline_size - optimized_size = 0 bytes
size_reduction_percent = (size_reduction / baseline_size) × 100 = 0.00%
```

**代码位置**：`src/result_evaluator.py` - `evaluate()` 方法

```python
# 体积指标计算
metrics.size_reduction = baseline_size - optimized_size
metrics.size_reduction_percent = (
    metrics.size_reduction / baseline_size * 100
)

# .text段指标计算
metrics.text_section_reduction = baseline_text_size - optimized_text_size
metrics.text_section_reduction_percent = (
    metrics.text_section_reduction / baseline_text_size * 100
)

# 综合评分
metrics.efficiency_score = self._calculate_efficiency_score(metrics)
```

**效率得分计算公式**：
```python
volume_score = min(100, size_reduction_percent × 10)
perf_penalty = execution_time_change_percent × 5
efficiency_score = volume_score - perf_penalty
```

---

## 🎯 关键技术点

### 1. 三阶段编译流程

| 阶段 | 工具 | 输入 | 输出 | 目的 |
|------|------|------|------|------|
| 1 | clang | 源文件 | LLVM IR (.bc) | 生成中间表示 |
| 2 | opt | LLVM IR | 优化后的 IR | 应用自定义 Pass |
| 3 | clang | 优化后的 IR | 可执行文件 | 链接生成最终程序 |

### 2. Pass 流水线策略

项目提供 4 种预定义策略：

#### Minimal（最小优化）
```python
passes = ["-dce", "-globalopt"]
expected_size_reduction = 3-5%
risk_level = "low"
```

#### Standard（标准优化）⭐ 推荐
```python
passes = [
    "-dce", "-bdce", "-globaldce",
    "-globalopt", "-mergefunc",
    "-strip-dead-prototypes"
]
expected_size_reduction = 8-12%
risk_level = "medium"
```

#### Aggressive（激进优化）
```python
passes = [
    "-dce", "-bdce", "-globaldce", "-gvn",
    "-globalopt", "-mergefunc", "-sroa",
    "-function-attrs", "-strip-dead-prototypes", "-strip"
]
expected_size_reduction = 15-20%
risk_level = "high"
```

#### Balanced（平衡优化）
```python
passes = [
    "-dce", "-bdce", "-globaldce",
    "-globalopt", "-mergefunc",
    "-strip-dead-prototypes", "-function-attrs"
]
expected_size_reduction = 10-14%
risk_level = "low"
```

### 3. 体积统计机制

使用 Linux `size` 命令解析 ELF 文件：

```bash
$ size program
   text    data     bss     dec     hex filename
   1496     600       8    2104     838 program
```

**代码实现**：`src/compiler_executor.py` - `_collect_artifact_info()`

```python
def _collect_artifact_info(self, result: CompilationResult):
    # 获取文件总大小
    result.file_size = os.path.getsize(output_file)
    
    # 使用size命令获取段信息
    size_output = subprocess.run(
        ["size", output_file],
        capture_output=True, text=True
    ).stdout
    
    # 解析输出
    lines = size_output.strip().split('\n')
    parts = lines[-1].split()
    result.text_section_size = int(parts[0])  # 代码段
    result.data_section_size = int(parts[1])  # 数据段
    result.bss_section_size = int(parts[2])   # BSS段
```

---

## 📊 数据流图

```
┌─────────────────────────────────────────────────────────────┐
│                    源文件 (program.c)                        │
└─────────────────────────────────────────────────────────────┘
                            │
                ┌───────────┴───────────┐
                │                       │
                ▼                       ▼
    ┌──────────────────┐    ┌──────────────────┐
    │  基准编译 (-Oz)   │    │  优化编译流程     │
    └──────────────────┘    └──────────────────┘
                │                       │
                │           ┌───────────┴───────────┐
                │           │                       │
                │           ▼                       ▼
                │   ┌──────────────┐      ┌──────────────┐
                │   │ 生成 LLVM IR │      │ 应用 Pass    │
                │   │ (clang -Oz)  │      │ (opt)        │
                │   └──────────────┘      └──────────────┘
                │           │                       │
                │           └───────────┬───────────┘
                │                       ▼
                │               ┌──────────────┐
                │               │ 链接生成可执行│
                │               │ (clang -Oz)  │
                │               └──────────────┘
                │                       │
                ▼                       ▼
    ┌──────────────────┐    ┌──────────────────┐
    │ baseline         │    │ optimized        │
    │ size: 16384 B    │    │ size: 16384 B    │
    │ text: 1496 B     │    │ text: 1496 B     │
    └──────────────────┘    └──────────────────┘
                │                       │
                └───────────┬───────────┘
                            ▼
                ┌──────────────────────┐
                │   评估优化效果        │
                │ size_reduction: 0 B  │
                │ reduction_%: 0.00%   │
                └──────────────────────┘
```

---

## ⚠️ 当前问题分析

### 为什么体积减小为 0？

1. **`-Oz` 已经非常彻底**
   - `-Oz` 包含了大部分体积优化 Pass
   - 额外的 Pass 与 `-Oz` 高度重复

2. **测试程序太简单**
   - 简单程序没有可优化的空间
   - 没有死代码、重复函数、未使用变量

3. **Pass 选择问题**
   - 当前 Pass 流水线主要是 `-Oz` 已包含的 Pass
   - 缺少更高级的优化（如 LTO、Polly）

### 解决方案

1. **使用复杂程序**
   ```bash
   python3 test_complex.py  # 包含死代码、重复函数的复杂程序
   ```

2. **使用真实程序**
   ```bash
   # SPEC2006 基准测试
   python3 -m src.main /path/to/bzip2.c -s aggressive
   ```

3. **添加更高级的 Pass**
   - LTO（链接时优化）
   - Polly（多面体优化）
   - 自定义 Pass

---

## 🔍 调试和验证

### 查看编译产物大小
```bash
ls -lh results/
size results/test_optimization_baseline
size results/test_optimization_optimized
```

### 对比不同优化级别
```bash
# 编译不同版本
clang -O0 -o prog_O0 program.c
clang -O2 -o prog_O2 program.c
clang -Oz -o prog_Oz program.c

# 对比大小
size prog_O0 prog_O2 prog_Oz
```

### 查看 Pass 执行效果
```bash
# 查看 opt 应用 Pass 前后的差异
opt -print-before-all -print-after-all -dce -o output.bc input.bc
```

---

## 📚 相关代码文件

| 文件 | 功能 | 关键方法 |
|------|------|----------|
| `src/main.py` | 主流程控制 | `optimize()` |
| `src/compiler_executor.py` | 编译器执行 | `compile()`, `compile_with_passes()` |
| `src/result_evaluator.py` | 结果评估 | `evaluate()` |
| `src/llvm_pass_manager.py` | Pass 管理 | `create_size_optimization_pipeline()` |

---

## 🎯 总结

当前项目实现了一个**三阶段优化编译流程**：

1. **基准编译**：使用 `-Oz` 生成基准可执行文件
2. **Pass 优化**：在 LLVM IR 层面应用自定义 Pass 流水线
3. **效果评估**：对比体积差异并计算优化效果

**核心思想**：在 LLVM 最激进的体积优化（`-Oz`）基础上，通过精心设计的 Pass 流水线，尝试实现进一步的代码体积压缩。

**实际效果**：对于简单程序，由于 `-Oz` 已经优化到极致，额外的 Pass 难以产生显著效果。需要使用复杂的真实程序（如 SPEC2006）才能看到明显的优化效果。
