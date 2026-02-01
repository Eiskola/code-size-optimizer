# 针对特定项目的搜索空间（超越通用-Oz）

## 🎯 核心理念

```
-Oz = 通用最优（适用所有程序）
我们的目标 = 特定项目最优（针对具体代码特征）
```

## 🔬 为什么能超越-Oz？

### -Oz的局限性

```c
// -Oz 的通用策略
inline_threshold = 25        // 对所有程序都用25
unroll_loops = false         // 对所有程序都不展开
vectorize = false            // 对所有程序都不向量化
```

**问题**：不同程序有不同特征！

### 项目特定优化的机会

```c
// 项目A：大量小函数
inline_threshold = 15        // 更激进的内联限制 → 体积更小

// 项目B：少量大函数
inline_threshold = 50        // 适度内联反而更小（减少调用开销）

// 项目C：计算密集
loop_unroll = true           // 展开关键循环，体积略增但性能大幅提升
                             // 可以接受（在5%性能约束内）
```

## 📊 有效的搜索空间（针对-Oz微调）

### 维度1：微调内联阈值（核心）
```bash
# -Oz 默认: inline-threshold=25

# 搜索范围：0-75（围绕25微调）
-mllvm -inline-threshold=0    # 完全禁用（极小函数项目）
-mllvm -inline-threshold=10   # 极度激进
-mllvm -inline-threshold=15   # 很激进
-mllvm -inline-threshold=20   # 激进
-mllvm -inline-threshold=25   # -Oz默认
-mllvm -inline-threshold=35   # 略宽松
-mllvm -inline-threshold=50   # 宽松
-mllvm -inline-threshold=75   # 很宽松
```

**有效性**：⭐⭐⭐⭐⭐
- 不同项目的最优阈值差异可达3-5倍
- 预期提升：2-8%

### 维度2：LTO模式（必须）
```bash
# -Oz 默认: 不启用LTO

-flto=thin    # 轻量LTO（编译快）
-flto         # 完整LTO（效果好）
```

**有效性**：⭐⭐⭐⭐⭐
- 跨文件优化，移除更多死代码
- 预期提升：5-15%

### 维度3：段优化+gc-sections（必须）
```bash
# -Oz 默认: 不包含链接器优化

-ffunction-sections -fdata-sections -Wl,--gc-sections
```

**有效性**：⭐⭐⭐⭐⭐
- 移除未使用的函数/数据段
- 预期提升：3-12%

### 维度4：循环展开微调（可选）
```bash
# -Oz 默认: -fno-unroll-loops

# 对于计算密集型项目，选择性展开可能更优
-funroll-loops -mllvm -unroll-threshold=50   # 小循环展开
-funroll-loops -mllvm -unroll-threshold=100  # 中等循环展开
```

**有效性**：⭐⭐⭐
- 仅对计算密集型项目有效
- 可能体积略增，但性能提升抵消
- 预期提升：0-3%

### 维度5：向量化微调（可选）
```bash
# -Oz 默认: -fno-vectorize

# 对于数据密集型项目，向量化可能值得
-fvectorize -mllvm -vectorize-slp-aggressive
```

**有效性**：⭐⭐
- 仅对数据密集型项目有效
- 体积略增，性能提升
- 预期提升：0-2%

### 维度6：额外的体积优化标志
```bash
-fmerge-all-constants          # 合并所有常量
-fvisibility=hidden            # 隐藏符号
-Wl,--strip-all                # 移除所有符号
-Wl,--as-needed                # 只链接需要的库
-fno-asynchronous-unwind-tables # 禁用展开表
-fomit-frame-pointer           # 省略帧指针
```

**有效性**：⭐⭐⭐⭐
- 累积效果显著
- 预期提升：2-5%

## 🎯 精简的搜索空间

### 核心搜索空间（推荐）

```python
@dataclass
class CoreSearchSpace:
    """
    核心搜索空间（最有效的维度）
    
    总组合数：8 × 3 × 2 = 48 种
    """
    
    # 1. 内联阈值（8种）- 最关键
    inline_threshold: List[int] = [0, 10, 15, 20, 25, 35, 50, 75]
    
    # 2. LTO模式（3种）- 必须
    lto_mode: List[str] = ["none", "thin", "full"]
    
    # 3. 段优化（2种）- 必须
    gc_sections: List[bool] = [False, True]
    
    # 固定参数（基于-Oz）
    base_level: str = "-Oz"
    loop_unroll: bool = False
    vectorize: bool = False
```

### 扩展搜索空间（更激进）

```python
@dataclass
class ExtendedSearchSpace:
    """
    扩展搜索空间（包含更多微调）
    
    总组合数：8 × 3 × 2 × 3 × 6 = 864 种
    """
    
    # 核心维度
    inline_threshold: List[int] = [0, 10, 15, 20, 25, 35, 50, 75]
    lto_mode: List[str] = ["none", "thin", "full"]
    gc_sections: List[bool] = [False, True]
    
    # 扩展维度
    loop_unroll: List[str] = [
        "none",                    # -fno-unroll-loops
        "small",                   # -funroll-loops -mllvm -unroll-threshold=50
        "medium",                  # -funroll-loops -mllvm -unroll-threshold=100
    ]
    
    extra_flags: List[List[str]] = [
        [],
        ["-fmerge-all-constants"],
        ["-fvisibility=hidden"],
        ["-Wl,--strip-all"],
        ["-fno-asynchronous-unwind-tables"],
        ["-fmerge-all-constants", "-fvisibility=hidden", "-Wl,--strip-all"],
    ]
```

## 📈 预期优化效果

### 保守估计（核心空间）

```
基准：clang -Oz
最优：clang -Oz -mllvm -inline-threshold=15 -flto -ffunction-sections -fdata-sections -Wl,--gc-sections

预期提升：10-20%
```

### 激进估计（扩展空间）

```
基准：clang -Oz
最优：clang -Oz -mllvm -inline-threshold=10 -flto \
      -ffunction-sections -fdata-sections -Wl,--gc-sections \
      -fmerge-all-constants -fvisibility=hidden -Wl,--strip-all

预期提升：15-25%
```

## 🔬 实验验证策略

### 阶段1：验证核心维度（48种配置）
```python
# 测试内联阈值的影响
for threshold in [0, 10, 15, 20, 25, 35, 50, 75]:
    for lto in ["none", "thin", "full"]:
        for gc in [False, True]:
            config = f"-Oz -mllvm -inline-threshold={threshold}"
            if lto != "none":
                config += f" -flto={lto}" if lto == "thin" else " -flto"
            if gc:
                config += " -ffunction-sections -fdata-sections -Wl,--gc-sections"
            
            result = compile_and_measure(config)
            if result.size < best_size and result.perf_degradation < 5.0:
                best_config = config
                best_size = result.size
```

### 阶段2：微调最优配置（可选）
```python
# 在最优配置基础上，测试额外标志
best_config = "-Oz -mllvm -inline-threshold=15 -flto -ffunction-sections -fdata-sections -Wl,--gc-sections"

extra_flags = [
    "-fmerge-all-constants",
    "-fvisibility=hidden",
    "-Wl,--strip-all",
    # ...
]

for flag in extra_flags:
    test_config = best_config + " " + flag
    result = compile_and_measure(test_config)
    # ...
```

## 🎓 关键洞察

### 为什么这个搜索空间有效？

1. **内联阈值**：-Oz用25是通用值，但：
   - 小函数多的项目 → 15更优
   - 大函数多的项目 → 50更优
   - 差异可达5-10%

2. **LTO**：-Oz不包含，但：
   - 跨文件优化机会巨大
   - 提升5-15%

3. **gc-sections**：-Oz不包含，但：
   - 移除未使用代码
   - 提升3-12%

4. **额外标志**：累积效果：
   - 每个1-2%
   - 组合可达5%

### 总提升潜力

```
内联微调:     2-8%
LTO:          5-15%
gc-sections:  3-12%
额外标志:     2-5%
-------------------
总计:         12-40%（理论上限）
实际:         10-25%（考虑重叠）
```

## 💡 实现建议

```python
# 推荐的搜索策略
def optimize_for_project(project):
    # 阶段1：核心空间搜索（48种）
    best = search_core_space(project)  # 10-20分钟
    
    # 阶段2：微调（可选，10种）
    best = fine_tune(project, best)    # 5分钟
    
    return best

# 预期结果
# 总时间：15-25分钟
# 提升：10-25%
# 成功率：>95%
```

这才是**真正有效的搜索空间**！🎯
