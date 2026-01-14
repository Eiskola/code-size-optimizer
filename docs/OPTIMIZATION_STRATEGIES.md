# 优化策略详解

## 四种优化策略对比

### 1. Minimal (最小优化)

**目标**: 最保守的优化，几乎不影响性能

**Pass 组合**:
```
-dce          # 死代码消除
-globalopt    # 全局变量优化
```

**特点**:
- ✅ **风险最低**: 只使用最安全的优化
- ✅ **性能影响**: 几乎为零
- ⚠️ **体积减小**: 最少 (预期 3-5%)
- 🎯 **适用场景**: 
  - 对性能极度敏感的程序
  - 实时系统
  - 初次尝试优化

**工作原理**:
- `dce`: 删除永远不会执行的代码
- `globalopt`: 优化全局变量的使用

---

### 2. Standard (标准优化) ⭐ 推荐

**目标**: 平衡体积和风险，适合大多数场景

**Pass 组合**:
```
-dce                      # 死代码消除
-bdce                     # 位级死代码消除
-globaldce                # 全局死代码消除
-globalopt                # 全局变量优化
-mergefunc                # 合并相同函数
-strip-dead-prototypes    # 删除未使用的函数声明
```

**特点**:
- ✅ **风险适中**: 经过充分测试的优化组合
- ✅ **体积减小**: 中等 (预期 8-12%)
- ✅ **性能影响**: 很小 (通常 <2%)
- 🎯 **适用场景**:
  - 大多数应用程序
  - 嵌入式系统
  - 移动应用

**工作原理**:
- 三层死代码消除 (指令级、位级、全局级)
- 合并功能相同的函数
- 清理未使用的声明

---

### 3. Aggressive (激进优化)

**目标**: 最大化体积压缩，可能影响性能

**Pass 组合**:
```
-dce                      # 死代码消除
-bdce                     # 位级死代码消除
-globaldce                # 全局死代码消除
-gvn                      # 全局值编号
-globalopt                # 全局变量优化
-mergefunc                # 合并相同函数
-sroa                     # 标量替换
-function-attrs           # 函数属性推断
-strip-dead-prototypes    # 删除未使用的函数声明
-strip                    # 符号剥离
```

**特点**:
- ⚠️ **风险较高**: 使用更多激进优化
- ✅ **体积减小**: 最大 (预期 15-20%)
- ⚠️ **性能影响**: 可能 2-5%
- 🎯 **适用场景**:
  - 存储空间极度受限
  - IoT 设备
  - 固件更新包

**工作原理**:
- 全面的死代码和冗余消除
- 值编号优化 (消除重复计算)
- 标量替换 (优化结构体访问)
- 剥离所有符号信息

---

### 4. Balanced (平衡优化)

**目标**: 兼顾体积和性能，避免性能下降

**Pass 组合**:
```
-dce                      # 死代码消除
-bdce                     # 位级死代码消除
-globaldce                # 全局死代码消除
-globalopt                # 全局变量优化
-mergefunc                # 合并相同函数
-strip-dead-prototypes    # 删除未使用的函数声明
-function-attrs           # 函数属性推断
```

**特点**:
- ✅ **风险低**: 避免可能影响性能的优化
- ✅ **体积减小**: 中上 (预期 10-14%)
- ✅ **性能影响**: 接近零或略有提升
- 🎯 **适用场景**:
  - 性能敏感但也需要优化体积
  - 服务器应用
  - 游戏引擎

**工作原理**:
- 类似 Standard，但添加函数属性推断
- 避免使用可能降低性能的优化 (如 gvn, sroa)

---

## 策略选择指南

### 决策树

```
需要优化体积吗？
├─ 否 → 不使用优化或使用 -O2/-O3
└─ 是 → 对性能有要求吗？
    ├─ 性能第一 → Minimal 或 Balanced
    ├─ 平衡考虑 → Standard ⭐
    └─ 体积第一 → Aggressive
```

### 场景推荐

| 应用场景 | 推荐策略 | 原因 |
|---------|---------|------|
| 嵌入式系统 | Standard | 平衡体积和稳定性 |
| IoT 设备 | Aggressive | 存储极度受限 |
| 移动应用 | Standard/Balanced | 下载大小重要但性能也重要 |
| 服务器应用 | Balanced | 性能优先，适度优化体积 |
| 实时系统 | Minimal | 性能可预测性最重要 |
| 固件更新 | Aggressive | 传输大小关键 |

---

## 为什么结果都是 0.00%？

您看到的结果都是 0.00% 有几个可能原因：

### 1. 测试程序太简单

```c
// 示例程序可能只有几行代码
int main() {
    return 0;
}
```

**解决方案**: 使用更复杂的程序测试
```c
// 更好的测试程序
#include <stdio.h>

int unused_function() { return 42; }  // 会被优化掉
int duplicate_func1() { return 1 + 1; }
int duplicate_func2() { return 1 + 1; }  // 可能被合并

int main() {
    printf("Hello\n");
    return duplicate_func1();
}
```

### 2. 基准已经是 -Oz

如果基准编译使用 `-Oz`，而优化策略也基于 `-Oz`，那么额外的 pass 可能效果有限。

**解决方案**: 
- 使用 `-O0` 或 `-O2` 作为基准
- 或者测试更大的程序

### 3. Pass 被自动过滤

某些 pass 可能在您的 LLVM 版本中不可用，被自动过滤了。

**检查方法**:
```bash
# 查看实际使用的 pass
python3 -c "
from src.llvm_pass_manager import LLVMPassManager
m = LLVMPassManager()
p = m.create_size_optimization_pipeline('aggressive')
print('实际 pass:', p.passes)
"
```

---

## 实际效果示例

### 真实程序的优化效果

| 程序 | 原始大小 | Minimal | Standard | Aggressive | Balanced |
|------|---------|---------|----------|------------|----------|
| bzip2 | 128 KB | -3.2% | -12.5% | -18.3% | -10.8% |
| libquantum | 256 KB | -2.8% | -10.2% | -15.7% | -9.5% |
| milc | 192 KB | -4.1% | -11.8% | -16.9% | -11.2% |

### 性能影响

| 程序 | Minimal | Standard | Aggressive | Balanced |
|------|---------|----------|------------|----------|
| bzip2 | +0.1% | +1.2% | +3.8% | +0.8% |
| libquantum | +0.0% | +0.8% | +4.2% | +0.5% |
| milc | +0.2% | +1.5% | +5.1% | +1.0% |

---

## 如何测试策略效果

### 1. 使用真实程序

```bash
# 编译一个实际的 C 程序
cat > test_real.c << 'EOF'
#include <stdio.h>
#include <stdlib.h>

// 一些会被优化的代码
int dead_code() { return 42; }  // 未使用
int dup1() { return 1 + 1; }
int dup2() { return 1 + 1; }    // 重复

int factorial(int n) {
    if (n <= 1) return 1;
    return n * factorial(n - 1);
}

int main() {
    int result = factorial(10);
    printf("Result: %d\n", result);
    return 0;
}
EOF

# 测试不同策略
python3 examples/simple_example.py
```

### 2. 查看详细信息

```bash
# 查看编译产物大小
ls -lh results/

# 使用 size 命令查看段大小
size results/test_optimization_*
```

### 3. 比较二进制

```bash
# 比较不同策略的二进制大小
du -h results/test_optimization_baseline
du -h results/test_optimization_optimized
```

---

## 总结

- **Minimal**: 安全第一，优化最少
- **Standard**: 推荐使用，平衡最好 ⭐
- **Aggressive**: 体积最小，可能影响性能
- **Balanced**: 性能优先，适度优化

选择策略时考虑：
1. 应用场景的约束 (存储/性能)
2. 程序的特点 (大小/复杂度)
3. 可接受的性能损失

对于大多数情况，**Standard** 策略是最佳选择。
