# -*- coding: utf-8 -*-
"""
LLVM Pass 动态发现模块
Dynamic LLVM Pass Discovery Module

自动检测和验证当前 LLVM 版本支持的优化 pass，替代硬编码方式。
"""

import subprocess
import tempfile
import os
import json
import logging
from typing import Dict, List, Set, Optional
from dataclasses import dataclass, field
from enum import Enum

logger = logging.getLogger(__name__)


@dataclass
class PassInfo:
    """Pass 信息"""
    name: str
    available: bool = False
    category: str = "unknown"
    description: str = ""
    tested: bool = False


class PassDiscovery:
    """
    LLVM Pass 动态发现器
    
    自动检测当前 LLVM 版本支持的 pass，避免硬编码。
    """
    
    # 最小测试 IR
    TEST_IR = """
define i32 @test() {
  %1 = add i32 1, 2
  ret i32 %1
}

define i32 @main() {
  %1 = call i32 @test()
  ret i32 %1
}
"""
    
    # Pass 分类规则（基于名称模式）
    CATEGORY_PATTERNS = {
        "dead_code": ["dce", "bdce", "globaldce", "adce"],
        "function": ["mergefunc", "globalopt", "function-attrs"],
        "constant": ["gvn", "sccp", "ipsccp"],
        "inline": ["inline", "always-inline"],
        "loop": ["loop-", "licm", "indvars"],
        "symbol": ["strip", "internalize"],
        "simplify": ["simplifycfg", "instsimplify", "instcombine"],
        "memory": ["sroa", "mem2reg", "memcpyopt"],
    }
    
    def __init__(self, opt_path: str = "opt"):
        """
        初始化 Pass 发现器
        
        Args:
            opt_path: opt 工具路径
        """
        self.opt_path = opt_path
        self.logger = logging.getLogger(__name__)
        self._available_passes: Dict[str, PassInfo] = {}
        self._cache_file = os.path.expanduser("~/.cache/llvm_passes.json")
        
    def discover_all(self, force_refresh: bool = False) -> Dict[str, PassInfo]:
        """
        发现所有可用的 pass
        
        Args:
            force_refresh: 强制刷新，忽略缓存
            
        Returns:
            Pass 信息字典
        """
        # 尝试从缓存加载
        if not force_refresh and self._load_cache():
            self.logger.info(f"从缓存加载了 {len(self._available_passes)} 个 pass")
            return self._available_passes
        
        self.logger.info("开始发现可用的 LLVM pass...")
        
        # 获取候选 pass 列表
        candidates = self._get_candidate_passes()
        
        # 测试每个 pass
        for pass_name in candidates:
            if self._test_pass(pass_name):
                category = self._categorize_pass(pass_name)
                self._available_passes[pass_name] = PassInfo(
                    name=pass_name,
                    available=True,
                    category=category,
                    tested=True
                )
        
        self.logger.info(f"发现 {len(self._available_passes)} 个可用 pass")
        
        # 保存到缓存
        self._save_cache()
        
        return self._available_passes
    
    def _get_candidate_passes(self) -> Set[str]:
        """获取候选 pass 列表"""
        candidates = set()
        
        # 从 opt --help 获取
        candidates.update(self._parse_opt_help())
        
        # 添加常用 pass
        candidates.update([
            "dce", "bdce", "globaldce", "adce",
            "mergefunc", "globalopt", "function-attrs",
            "gvn", "sccp", "ipsccp",
            "inline", "always-inline",
            "loop-deletion", "loop-idiom", "loop-simplify",
            "strip", "strip-debug", "strip-dead-prototypes",
            "internalize",
            "simplifycfg", "instsimplify", "instcombine",
            "sroa", "mem2reg", "memcpyopt",
        ])
        
        return candidates
    
    def _parse_opt_help(self) -> Set[str]:
        """解析 opt --help 输出"""
        passes = set()
        try:
            result = subprocess.run(
                [self.opt_path, "--help"],
                capture_output=True,
                text=True,
                timeout=10
            )
            
            # 解析输出，查找 pass 名称
            for line in result.stdout.split('\n'):
                line = line.strip()
                if line.startswith('--'):
                    # 提取 pass 名称
                    parts = line.split()
                    if parts:
                        pass_name = parts[0].lstrip('-')
                        if pass_name and not pass_name.startswith('help'):
                            passes.add(pass_name)
        except Exception as e:
            self.logger.debug(f"解析 opt --help 失败: {e}")
        
        return passes
    
    def _test_pass(self, pass_name: str) -> bool:
        """
        测试 pass 是否可用
        
        Args:
            pass_name: Pass 名称
            
        Returns:
            是否可用
        """
        try:
            with tempfile.NamedTemporaryFile(mode='w', suffix='.ll', delete=False) as f:
                f.write(self.TEST_IR)
                ir_file = f.name
            
            try:
                # 测试 legacy pass manager
                result = subprocess.run(
                    [self.opt_path, f"-{pass_name}", "-S", ir_file],
                    capture_output=True,
                    text=True,
                    timeout=5
                )
                
                # 检查是否成功
                if result.returncode == 0:
                    return True
                
                # 检查错误信息
                stderr_lower = result.stderr.lower()
                if "unknown" in stderr_lower or "invalid" in stderr_lower:
                    return False
                
                # 有些 pass 可能需要特定条件，但不代表不可用
                return True
                
            finally:
                os.unlink(ir_file)
                
        except Exception as e:
            self.logger.debug(f"测试 pass {pass_name} 失败: {e}")
            return False
    
    def _categorize_pass(self, pass_name: str) -> str:
        """根据名称对 pass 分类"""
        for category, patterns in self.CATEGORY_PATTERNS.items():
            for pattern in patterns:
                if pattern in pass_name:
                    return category
        return "other"
    
    def _load_cache(self) -> bool:
        """从缓存加载"""
        try:
            if os.path.exists(self._cache_file):
                with open(self._cache_file, 'r') as f:
                    data = json.load(f)
                    
                # 验证缓存版本
                if data.get("opt_path") == self.opt_path:
                    self._available_passes = {
                        name: PassInfo(**info)
                        for name, info in data.get("passes", {}).items()
                    }
                    return True
        except Exception as e:
            self.logger.debug(f"加载缓存失败: {e}")
        
        return False
    
    def _save_cache(self):
        """保存到缓存"""
        try:
            os.makedirs(os.path.dirname(self._cache_file), exist_ok=True)
            
            data = {
                "opt_path": self.opt_path,
                "passes": {
                    name: {
                        "name": info.name,
                        "available": info.available,
                        "category": info.category,
                        "description": info.description,
                        "tested": info.tested
                    }
                    for name, info in self._available_passes.items()
                }
            }
            
            with open(self._cache_file, 'w') as f:
                json.dump(data, f, indent=2)
                
            self.logger.debug(f"缓存已保存到 {self._cache_file}")
        except Exception as e:
            self.logger.warning(f"保存缓存失败: {e}")
    
    def get_passes_by_category(self, category: str) -> List[str]:
        """获取指定类别的 pass"""
        return [
            name for name, info in self._available_passes.items()
            if info.category == category and info.available
        ]
    
    def is_available(self, pass_name: str) -> bool:
        """检查 pass 是否可用"""
        return pass_name in self._available_passes and \
               self._available_passes[pass_name].available
    
    def filter_passes(self, pass_list: List[str]) -> List[str]:
        """过滤掉不可用的 pass"""
        if not self._available_passes:
            self.discover_all()
        
        filtered = []
        for pass_name in pass_list:
            clean_name = pass_name.lstrip('-')
            if self.is_available(clean_name):
                filtered.append(pass_name)
            else:
                self.logger.warning(f"Pass {pass_name} 不可用，已跳过")
        
        return filtered
    
    def suggest_alternatives(self, pass_name: str) -> List[str]:
        """为不可用的 pass 建议替代方案"""
        clean_name = pass_name.lstrip('-')
        
        if self.is_available(clean_name):
            return [pass_name]
        
        # 基于类别建议
        category = self._categorize_pass(clean_name)
        alternatives = self.get_passes_by_category(category)
        
        return [f"-{alt}" for alt in alternatives[:3]]
    
    def get_statistics(self) -> Dict[str, int]:
        """获取统计信息"""
        if not self._available_passes:
            self.discover_all()
        
        stats = {
            "total": len(self._available_passes),
            "available": sum(1 for p in self._available_passes.values() if p.available),
        }
        
        # 按类别统计
        for category in set(p.category for p in self._available_passes.values()):
            stats[f"category_{category}"] = len(self.get_passes_by_category(category))
        
        return stats
