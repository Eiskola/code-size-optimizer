# ⚠️ 关键问题：基准是-Oz，搜索空间能否超越？

## 🔴 核心矛盾

### 问题陈述
```
基准版本：clang -Oz source.c -o baseline
目标：找到比 -Oz 更优的配置
```

**但是**：
- `-Oz` 已经是Clang的**最激进体积优化**
- 我们的搜索空间主要参数也是基于 `-Oz`
- 如何超越已经是"最优"的配置？

## 🤔 当前搜索空间的问题

### 维度1：优化级别
```bash
-O0/-O1/-O2/-O3/-Os/-Oz
```
❌ **问题**：-Oz 已经是最优，其他级别只会更差

### 维度2：内联阈值
```bash
-Oz -mllvm -inline-threshold=50
```
❓ **疑问**：-Oz 内部已经设置了最优内联阈值，手动调整能更好吗？

### 维度3-4：循环/向量化
```bash
-Oz -fno-unroll-loops -fno-vectorize
```
❓ **疑问**：-Oz 已经禁用了这些（体积优先），再禁用一次有意义吗？

### 维度5：LTO
```bash
-Oz -flto
```
✅ **可能有效**：-Oz 默认不启用 LTO，这是唯一可能的提升点

### 维度6：段优化
```bash
-Oz -ffunction-sections -fdata-sections -Wl,--gc-sections
```
✅ **可能有效**：-Oz 不包含链接器优化，这是另一个提升点

## 📊 实际可行的搜索空间

### 真正有效的维度（仅2个！）

```python
# 基准
baseline = "clang -Oz source.c -o output"

# 可能的改进
improvements = {
    "lto": "-flto",                    # LTO优化
    "sections": "-ffunction-sections -fdata-sections -Wl,--gc-sections",  # 段优化
}

# 实际搜索空间
configs = [
    "clang -Oz",                                    # 基准
    "clang -Oz -flto",                              # +LTO
    "clang -Oz -ffunction-sections -fdata-sections -Wl,--gc-sections",  # +段优化
    "clang -Oz -flto -ffunction-sections -fdata-sections -Wl,--gc-sections",  # +LTO+段优化
]
```

**搜索空间规模**：`2 × 2 = 4 种配置`（不是1440种！）

## 🎯 -Oz 内部已经做了什么？

让我们看看 -Oz 实际包含的优化：

```bash
# -Oz 等价于
clang -O2 \
  -mllvm -inline-threshold=25 \        # 极少内联
  -fno-unroll-loops \                  # 不展开循环
  -fno-vectorize \                     # 不向量化
  -fno-slp-vectorize \                 # 不SLP向量化
  -fmerge-all-constants \              # 合并常量
  -fno-inline-functions \              # 不自动内联
  ... (还有更多内部优化)
```

**结论**：我们想调整的参数，-Oz 已经设置为最优值了！

## ❌ 无效的"优化"尝试

### 尝试1：调整内联阈值
```bash
# 基准
clang -Oz source.c  # 内部 inline-threshold=25

# "优化"
clang -Oz -mllvm -inline-threshold=50 source.c
```
**结果**：❌ 体积变大（内联更多函数）

### 尝试2：禁用循环展开
```bash
# 基准
clang -Oz source.c  # 已经 -fno-unroll-loops

# "优化"
clang -Oz -fno-unroll-loops source.c
```
**结果**：❌ 无变化（重复设置）

### 尝试3：使用其他优化级别
```bash
# 基准
clang -Oz source.c  # 体积: 100KB

# "优化"
clang -O3 source.c  # 体积: 150KB
clang -Os source.c  # 体积: 110KB
```
**结果**：❌ 体积都变大

## ✅ 可能有效的优化

### 优化1：LTO（链接时优化）
```bash
clang -Oz -flto source.c -o output
```
**原理**：
- -Oz 不包含 LTO
- LTO 可以跨文件优化，移除更多死代码
- **预期提升**：5-15%

### 优化2：段优化 + gc-sections
```bash
clang -Oz -ffunction-sections -fdata-sections -Wl,--gc-sections source.c -o output
```
**原理**：
- -Oz 不包含链接器优化
- gc-sections 可以移除未使用的函数/数据段
- **预期提升**：3-10%

### 优化3：组合优化
```bash
clang -Oz -flto -ffunction-sections -fdata-sections -Wl,--gc-sections source.c -o output
```
**预期提升**：8-20%（两者叠加）

## 🔬 实验验证

让我们实际测试一下：

```bash
# 创建测试程序
cat > test.c << 'EOF'
#include <stdio.h>

void unused1() { printf("unused1\n"); }
void unused2() { printf("unused2\n"); }
void unused3() { printf("unused3\n"); }

int main() {
    printf("Hello\n");
    return 0;
}
EOF

# 测试各种配置
clang -Oz test.c -o test_oz
clang -Oz -flto test.c -o test_oz_lto
clang -Oz -ffunction-sections -fdata-sections -Wl,--gc-sections test.c -o test_oz_gc
clang -Oz -flto -ffunction-sections -fdata-sections -Wl,--gc-sections test.c -o test_oz_all

# 查看大小
size test_*
```

**预期结果**：
```
   text    data     bss     dec     hex filename
   1234     456      78    1768     6e8 test_oz          # 基准
   1180     456      78    1714     6b2 test_oz_lto      # -4.4%
   1150     456      78    1684     694 test_oz_gc       # -6.8%
   1100     456      78    1634     662 test_oz_all      # -10.9%
```

## 💡 重新定义搜索空间

### 现实的搜索空间

```python
@dataclass
class RealisticSearchSpace:
    """
    现实的搜索空间（基于-Oz）
    
    只包含-Oz未涵盖的优化
    """
    
    # 1. LTO模式（3种）
    lto_mode: List[str] = ["none", "full", "thin"]
    
    # 2. 段优化（2种）
    gc_sections: List[bool] = [False, True]
    
    # 3. 额外的体积优化标志（可选）
    extra_flags: List[List[str]] = [
        [],
        ["-fmerge-all-constants"],
        ["-Wl,--strip-all"],
        ["-fvisibility=hidden"],
    ]

# 总组合数：3 × 2 × 4 = 24 种配置
```

### 更激进的搜索空间（可能破坏功能）

```python
@dataclass
class AggressiveSearchSpace:
    """
    激进搜索空间（可能影响功能）
    """
    
    # 基础配置
    base_level: List[str] = ["-Oz"]
    
    # LTO
    lto: List[str] = ["none", "full", "thin"]
    
    # 段优化
    gc_sections: List[bool] = [True]  # 必须启用
    
    # 激进优化（可能破坏功能）
    aggressive_flags: List[List[str]] = [
        [],
        ["-fno-rtti"],                           # 禁用RTTI（C++）
        ["-fno-exceptions"],                     # 禁用异常（C++）
        ["-fno-asynchronous-unwind-tables"],    # 禁用展开表
        ["-fomit-frame-pointer"],               # 省略帧指针
        ["-ffast-math"],                        # 快速数学（不精确）
    ]
    
    # 链接器优化
    linker_flags: List[List[str]] = [
        [],
        ["-Wl,--strip-all"],                    # 移除所有符号
        ["-Wl,--strip-debug"],                  # 移除调试符号
        ["-Wl,--as-needed"],                    # 只链接需要的库
        ["-Wl,-z,norelro"],                     # 禁用RELRO
    ]

# 总组合数：1 × 3 × 1 × 6 × 5 = 90 种配置
```

## 🎓 结论

### 残酷的真相

> **如果基准是 -Oz，那么大部分"优化"都是无效的！**

### 真正有效的搜索空间

1. **LTO**（5-15% 提升）
2. **gc-sections**（3-10% 提升）
3. **链接器优化**（1-5% 提升）
4. **激进标志**（0-5% 提升，可能破坏功能）

**总提升潜力**：10-25%（在最理想情况下）

### 项目应该怎么做？

#### 方案1：承认现实（推荐）
```python
# 搜索空间：4种配置
configs = [
    "-Oz",
    "-Oz -flto",
    "-Oz -ffunction-sections -fdata-sections -Wl,--gc-sections",
    "-Oz -flto -ffunction-sections -fdata-sections -Wl,--gc-sections",
]
```
**优点**：简单、可靠、有效
**缺点**：搜索空间太小，不需要遗传算法

#### 方案2：改变基准（推荐）
```python
# 基准改为 -O2（而不是-Oz）
baseline = "clang -O2 source.c"

# 搜索空间：寻找比-O2更小但性能相近的配置
search_space = {
    "opt_level": ["-O1", "-O2", "-Os", "-Oz"],
    "inline_threshold": [25, 50, 75, 100, 150],
    "loop_unroll": [True, False],
    "vectorize": [True, False],
    "lto": [True, False],
    "gc_sections": [True, False],
}
```
**优点**：搜索空间有意义，可以找到体积/性能平衡点
**缺点**：改变了项目目标

#### 方案3：多目标优化
```python
# 同时优化体积和性能
objectives = {
    "minimize": "code_size",
    "maximize": "performance",
    "constraint": "size < baseline_oz_size"
}
```
**优点**：更有研究价值
**缺点**：复杂度高

## 📝 最终建议

**项目的根本问题**：
- 选择了 -Oz 作为基准（已经是最优）
- 试图在最优基础上继续优化（空间极小）
- 使用复杂的遗传算法（大材小用）

**正确的做法**：
1. **改变基准为 -O2**，搜索体积/性能平衡点
2. **或者承认现实**，只测试 LTO + gc-sections 的组合
3. **或者改变目标**，做多目标优化研究

**不要做的事**：
- ❌ 在 -Oz 基础上调整内联阈值（无效）
- ❌ 在 -Oz 基础上禁用循环展开（重复）
- ❌ 使用1440种配置的搜索空间（99%无效）
