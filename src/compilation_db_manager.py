# -*- coding: utf-8 -*-
"""
编译数据库管理器
Compilation Database Manager

功能：
1. 使用 bear 拦截 make 命令生成 compile_commands.json
2. 解析 compile_commands.json 获取完整的编译命令
3. 基于编译命令进行优化搜索

优势：
1. 正确性：获取实际执行的编译命令，而非解析Makefile
2. 完整性：包含所有标志、宏定义、包含路径
3. 标准格式：compile_commands.json 是标准格式
4. 安全性：不会因为Makefile解析错误导致问题
"""

import os
import sys
import json
import subprocess
import logging
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from dataclasses import dataclass
from pathlib import Path

# 导入Pass发现模块
from .pass_discovery import PassDiscovery

logger = logging.getLogger(__name__)


@dataclass
class CompileCommand:
    """编译命令（从compile_commands.json解析）"""
    file: str
    directory: str
    command: str
    arguments: List[str]
    output: str = ""
    
    def get_compiler(self) -> str:
        """获取编译器"""
        return self.arguments[0] if self.arguments else "gcc"
    
    def get_flags(self) -> List[str]:
        """获取编译标志"""
        if len(self.arguments) > 1:
            return self.arguments[1:]
        return []
    
    def get_defines(self) -> Dict[str, str]:
        """提取宏定义"""
        defines = {}
        for flag in self.get_flags():
            if flag.startswith("-D"):
                if "=" in flag:
                    name, value = flag[2:].split("=", 1)
                else:
                    name, value = flag[2:], "1"
                defines[name] = value
        return defines
    
    def get_include_paths(self) -> List[str]:
        """提取包含路径"""
        paths = []
        for flag in self.get_flags():
            if flag.startswith("-I"):
                paths.append(flag[2:])
        return paths


@dataclass
class CompilationDatabase:
    """编译数据库"""
    version: int
    commands: List[CompileCommand]
    
    def get_command_for_file(self, source_file: str) -> Optional[CompileCommand]:
        """获取源文件的编译命令"""
        for cmd in self.commands:
            if cmd.file.endswith(source_file) or cmd.file == source_file:
                return cmd
        return None
    
    def get_all_source_files(self) -> List[str]:
        """获取所有源文件"""
        return [cmd.file for cmd in self.commands]
    
    def filter_by_extension(self, extensions: List[str] = None) -> 'CompilationDatabase':
        """按文件扩展名过滤"""
        if extensions is None:
            extensions = ['.c', '.cpp', '.cc', '.cxx']
        
        filtered_commands = [
            cmd for cmd in self.commands 
            if any(cmd.file.endswith(ext) for ext in extensions)
        ]
        
        return CompilationDatabase(
            version=self.version,
            commands=filtered_commands
        )


class CompilationDatabaseManager:
    """编译数据库管理器"""
    
    def __init__(self, project_root: str, clang_path: str = "clang"):
        self.project_root = project_root
        self.clang_path = clang_path
        
        self.db_path = os.path.join(project_root, "compile_commands.json")
        self.database: Optional[CompilationDatabase] = None
        
        # Pass发现器
        self.pass_discovery = PassDiscovery()
    
    def generate_with_bear(self, build_command: str = "make") -> bool:
        """
        使用 bear 生成 compile_commands.json
        
        Args:
            build_command: 构建命令，如 "make" 或 "make -j4"
            
        Returns:
            是否成功生成
        """
        logger.info(f"使用 bear 生成编译数据库...")
        logger.info(f"项目根目录: {self.project_root}")
        logger.info(f"构建命令: {build_command}")
        logger.info(f"预期编译数据库路径: {self.db_path}")
        
        # 检查 bear 是否安装
        bear_check = subprocess.run(["which", "bear"], capture_output=True, text=True)
        if bear_check.returncode != 0:
            logger.error("bear 未安装，请先安装: sudo apt install bear")
            logger.error(f"which bear 输出: {bear_check.stderr}")
            return False
        
        bear_path = bear_check.stdout.strip()
        logger.info(f"找到 bear 路径: {bear_path}")
        
        # 检查是否需要先 clean
        if not os.path.exists(os.path.join(self.project_root, "compile_commands.json")):
            logger.info("首次生成，需要完整构建...")
        
        try:
            # 执行构建命令，bear 会拦截并生成 compile_commands.json
            bear_command = f"bear -- {build_command}"
            logger.info(f"执行完整命令: {bear_command}")
            
            result = subprocess.run(
                bear_command,
                shell=True,
                cwd=self.project_root,
                capture_output=True,
                text=True,
                timeout=600  # 10分钟超时
            )
            
            logger.info(f"命令返回码: {result.returncode}")
            logger.info(f"命令标准输出: {result.stdout}")
            if result.stderr:
                logger.warning(f"命令标准错误: {result.stderr}")
            
            # 检查是否生成了数据库
            logger.info(f"检查编译数据库是否生成: {self.db_path}")
            if os.path.exists(self.db_path):
                logger.info(f"编译数据库已生成，大小: {os.path.getsize(self.db_path)} bytes")
                return self.load()
            else:
                logger.error(f"编译数据库未生成，路径不存在")
                
                # 检查项目目录内容
                project_files = os.listdir(self.project_root)
                logger.info(f"项目目录内容: {project_files}")
                
                # 检查src目录
                src_dir = os.path.join(self.project_root, "src")
                if os.path.exists(src_dir):
                    src_files = os.listdir(src_dir)
                    logger.info(f"src目录内容: {src_files}")
                
                return False
            
        except subprocess.TimeoutExpired:
            logger.error("构建超时")
            return False
        except Exception as e:
            logger.error(f"生成编译数据库失败: {e}")
            import traceback
            logger.error(f"异常堆栈: {traceback.format_exc()}")
            return False
    
    def load(self) -> bool:
        """加载已有的 compile_commands.json"""
        if not os.path.exists(self.db_path):
            logger.warning(f"编译数据库不存在: {self.db_path}")
            return False
        
        try:
            with open(self.db_path, 'r') as f:
                data = json.load(f)
            
            # 解析命令
            commands = []
            
            # 处理标准 compile_commands.json 格式（直接是命令列表）
            if isinstance(data, list):
                command_list = data
                version = 0  # 默认版本
            # 处理旧格式（带有 version 和 commands 字段的字典）
            elif isinstance(data, dict):
                command_list = data.get("commands", [])
                version = data.get("version", 0)
            else:
                logger.error(f"编译数据库格式错误: {type(data)}")
                return False
            
            for item in command_list:
                # 优先使用 arguments 字段
                if "arguments" in item:
                    arguments = item["arguments"]
                elif "command" in item:
                    # 解析 command 字符串
                    arguments = self._parse_command_string(item["command"])
                else:
                    arguments = []
                
                cmd = CompileCommand(
                    file=item.get("file", ""),
                    directory=item.get("directory", ""),
                    command=item.get("command", ""),
                    arguments=arguments,
                    output=item.get("output", "")
                )
                commands.append(cmd)
            
            self.database = CompilationDatabase(
                version=version,
                commands=commands
            )
            
            logger.info(f"加载了 {len(commands)} 个编译命令")
            return True
            
        except Exception as e:
            logger.error(f"加载编译数据库失败: {e}")
            logger.error(f"异常类型: {type(e).__name__}")
            import traceback
            logger.error(f"异常堆栈: {traceback.format_exc()}")
            return False
    
    def _parse_command_string(self, command: str) -> List[str]:
        """解析命令字符串为参数列表"""
        import shlex
        try:
            return shlex.split(command)
        except Exception:
            return command.split()
    
    def get_optimized_compile_command(
        self,
        compile_cmd: CompileCommand,
        frontend: str,
        passes: str,
        backend: str
    ) -> str:
        """
        基于原始编译命令构建优化后的三阶段编译命令
        
        Args:
            compile_cmd: 原始编译命令
            frontend: 前端优化级别
            passes: Pass流水线
            backend: 后端优化级别
            
        Returns:
            三阶段编译命令（用 && 连接）
        """
        # 提取原始编译命令的关键部分
        original_args = compile_cmd.arguments
        compiler = original_args[0] if original_args else "gcc"
        original_flags = original_args[1:] if len(original_args) > 1 else []
        
        # 移除可能冲突的标志
        filtered_flags = [
            f for f in original_flags 
            if not f.startswith("-O")  # 移除原有的 -O 标志
            and f != "-c"              # 移除 -c，我们在三阶段中处理
            and not f.startswith("-emit-llvm")
        ]
        
        flags_str = " ".join(filtered_flags)
        
        # 生成IR文件名
        ir_file = compile_cmd.file.replace('.c', '.bc').replace('.cpp', '.bc')
        ir_file = os.path.join(os.path.dirname(ir_file), f"opt_{os.path.basename(ir_file)}")
        
        # 临时IR文件（在同一目录）
        source_dir = os.path.dirname(compile_cmd.file)
        source_name = os.path.basename(compile_cmd.file)
        temp_ir = os.path.join(source_dir, f"temp_{source_name}.bc")
        opt_ir = os.path.join(source_dir, f"opt_{source_name}.bc")
        
        # 阶段1: 生成IR（使用原始编译器的-O0版本）
        cmd1 = f"{compiler} {frontend} {flags_str} -emit-llvm -c {compile_cmd.file} -o {temp_ir}"
        
        # 阶段2: 运行优化Pass
        if passes:
            cmd2 = f"opt {passes} {temp_ir} -o {opt_ir}"
        else:
            cmd2 = f"cp {temp_ir} {opt_ir}"
        
        # 阶段3: 生成目标文件
        cmd3 = f"{compiler} {backend} -c {opt_ir} -o {{output}}"
        
        return f"{cmd1} && {cmd2} && {cmd3}"
    
    def build_optimized_executable(
        self,
        compile_cmd: CompileCommand,
        frontend: str,
        passes: str,
        backend: str,
        output_executable: str
    ) -> Tuple[bool, int]:
        """
        使用优化配置构建单个可执行文件（仅包含该源文件）
        
        Returns: (success, text_size)
        """
        import tempfile
        import shutil
        
        temp_dir = tempfile.mkdtemp()
        
        try:
            # 解析原始命令
            original_args = compile_cmd.arguments
            compiler = original_args[0] if original_args else self.clang_path
            original_flags = original_args[1:] if len(original_args) > 1 else []
            
            # 过滤冲突标志
            filtered_flags = [
                f for f in original_flags 
                if not f.startswith("-O") and f != "-c" and not f.startswith("-emit-llvm")
            ]
            flags_str = " ".join(filtered_flags)
            
            # 文件路径
            source = compile_cmd.file
            ir_file = os.path.join(temp_dir, "temp.bc")
            opt_ir = os.path.join(temp_dir, "opt.bc")
            obj_file = os.path.join(temp_dir, "output.o")
            
            # 阶段1: 生成IR
            cmd1 = f"{compiler} {frontend} {flags_str} -emit-llvm -c {source} -o {ir_file}"
            r1 = subprocess.run(cmd1, shell=True, capture_output=True, text=True, timeout=30)
            if r1.returncode != 0:
                logger.error(f"IR生成失败: {r1.stderr}")
                return False, 0
            
            # 阶段2: 运行Pass
            if passes:
                cmd2 = f"opt {passes} {ir_file} -o {opt_ir}"
                r2 = subprocess.run(cmd2, shell=True, capture_output=True, text=True, timeout=30)
                if r2.returncode != 0:
                    logger.warning(f"Pass运行失败，使用原始IR")
                    shutil.copy(ir_file, opt_ir)
            else:
                shutil.copy(ir_file, opt_ir)
            
            # 阶段3: 生成目标文件
            cmd3 = f"{compiler} {backend} -c {opt_ir} -o {obj_file}"
            r3 = subprocess.run(cmd3, shell=True, capture_output=True, text=True, timeout=30)
            if r3.returncode != 0:
                logger.error(f"目标文件生成失败: {r3.stderr}")
                return False, 0
            
            # 链接生成可执行文件
            link_cmd = [self.clang_path, "-Oz", "-o", output_executable, obj_file]
            r_link = subprocess.run(link_cmd, capture_output=True, text=True, timeout=60)
            if r_link.returncode != 0:
                logger.error(f"链接失败: {r_link.stderr}")
                return False, 0
            
            # 获取.text段大小
            text_size = self._get_text_size(output_executable)
            return True, text_size
            
        except Exception as e:
            logger.error(f"编译失败: {e}")
            return False, 0
            
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)
    
    def _get_text_size(self, executable: str) -> int:
        """获取.text段大小"""
        try:
            result = subprocess.run(
                ["size", executable],
                capture_output=True, text=True, timeout=10
            )
            if result.returncode == 0:
                parts = result.stdout.strip().split('\n')[-1].split()
                if parts:
                    return int(parts[0])
        except Exception as e:
            logger.error(f"获取.text段大小失败: {e}")
        return 0
    
    def build_full_project(
        self,
        category_configs: Dict[str, Dict],
        file_profiles: List,
        output_executable: str
    ) -> Tuple[bool, int]:
        """
        使用差异化配置构建完整项目
        
        Args:
            category_configs: 类别-配置映射
            file_profiles: 文件画像列表
            output_executable: 输出路径
            
        Returns: (success, text_size)
        """
        import tempfile
        import shutil
        from concurrent.futures import ThreadPoolExecutor, as_completed
        
        temp_dir = tempfile.mkdtemp()
        
        try:
            # 文件路径到类别的映射
            file_to_category = {p.path: p.suggested_category for p in file_profiles}
            
            obj_files = []
            
            # 并行编译每个文件
            def compile_single(source: str, compile_cmd: CompileCommand) -> Tuple[str, bool]:
                category = file_to_category.get(source, "medium")
                
                if category in category_configs:
                    cfg = category_configs[category]
                else:
                    cfg = {"frontend": "-O0", "passes": "", "backend": "-Oz"}
                
                # 解析原始命令
                original_args = compile_cmd.arguments
                compiler = original_args[0] if original_args else self.clang_path
                original_flags = original_args[1:] if len(original_args) > 1 else []
                
                filtered_flags = [
                    f for f in original_flags 
                    if not f.startswith("-O") and f != "-c" and not f.startswith("-emit-llvm")
                ]
                flags_str = " ".join(filtered_flags)
                
                # 文件路径
                source_name = os.path.basename(source)
                ir_file = os.path.join(temp_dir, f"temp_{source_name}.bc")
                opt_ir = os.path.join(temp_dir, f"opt_{source_name}.bc")
                obj_file = os.path.join(temp_dir, f"{source_name}.o")
                
                # 阶段1: 生成IR
                cmd1 = f"{compiler} {cfg['frontend']} {flags_str} -emit-llvm -c {source} -o {ir_file}"
                r1 = subprocess.run(cmd1, shell=True, capture_output=True, text=True, timeout=30)
                if r1.returncode != 0:
                    return source, False
                
                # 阶段2: 运行Pass
                passes = cfg.get('passes', '')
                if passes:
                    cmd2 = f"opt {passes} {ir_file} -o {opt_ir}"
                    r2 = subprocess.run(cmd2, shell=True, capture_output=True, text=True, timeout=30)
                    if r2.returncode != 0:
                        shutil.copy(ir_file, opt_ir)
                else:
                    shutil.copy(ir_file, opt_ir)
                
                # 阶段3: 生成目标文件
                cmd3 = f"{compiler} {cfg['backend']} -c {opt_ir} -o {obj_file}"
                r3 = subprocess.run(cmd3, shell=True, capture_output=True, text=True, timeout=30)
                if r3.returncode != 0:
                    return source, False
                
                obj_files.append(obj_file)
                return source, True
            
            with ThreadPoolExecutor(max_workers=8) as executor:
                futures = {
                    executor.submit(compile_single, cmd.file, cmd): cmd.file
                    for cmd in self.database.commands
                }
                
                for future in as_completed(futures):
                    source, success = future.result()
                    if not success:
                        logger.warning(f"编译失败: {source}")
            
            # 链接
            if not obj_files:
                logger.error("没有成功编译的文件")
                return False, 0
            
            link_cmd = [self.clang_path, "-Oz", "-o", output_executable] + obj_files
            r_link = subprocess.run(link_cmd, capture_output=True, text=True, timeout=120)
            if r_link.returncode != 0:
                logger.error(f"链接失败: {r_link.stderr}")
                return False, 0
            
            text_size = self._get_text_size(output_executable)
            return True, text_size
            
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)


def demo_compilation_database():
    """演示编译数据库的使用"""
    print("="*70)
    print("编译数据库管理器演示")
    print("="*70)
    
    project_dir = "/tmp/demo_project"
    
    if not os.path.exists(project_dir):
        os.makedirs(os.path.join(project_dir, "src"))
    
    # 创建简单项目
    with open(os.path.join(project_dir, "src", "main.c"), 'w') as f:
        f.write('''/* main.c */
#include <stdio.h>

int add(int a, int b) { return a + b; }
int sub(int a, int b) { return a - b; }

int main() {
    int result = add(1, 2);
    result = sub(result, 1);
    printf("Result: %d\\n", result);
    return 0;
}
''')
    
    with open(os.path.join(project_dir, "Makefile"), 'w') as f:
        f.write('''CC = gcc
CFLAGS = -Wall -O2 -DDEBUG=1 -I./include

all:
\tgcc $(CFLAGS) -c src/main.c -o src/main.o
\tgcc -o demo src/main.o

clean:
\trm -f src/*.o demo
''')
    
    # 创建编译数据库管理器
    manager = CompilationDatabaseManager(project_dir)
    
    # 1. 使用 bear 生成 compile_commands.json
    print("\\n步骤1: 生成编译数据库")
    print("运行: bear -- make clean && bear -- make")
    
    # 由于测试环境可能没有 bear，跳过实际生成
    if subprocess.run(["which", "bear"], capture_output=True).returncode != 0:
        print("警告: bear 未安装，跳过实际生成演示")
        print("请安装 bear: sudo apt install bear")
        
        # 演示手动创建
        print("\\n演示 compile_commands.json 结构:")
        demo_db = {
            "version": 4,
            "commands": [
                {
                    "file": "/tmp/demo_project/src/main.c",
                    "directory": "/tmp/demo_project",
                    "command": "gcc -Wall -O2 -DDEBUG=1 -I./include -c src/main.c -o src/main.o",
                    "arguments": ["gcc", "-Wall", "-O2", "-DDEBUG=1", "-I./include", "-c", "src/main.c", "-o", "src/main.o"]
                }
            ]
        }
        print(json.dumps(demo_db, indent=2))
        
        # 解析示例
        cmd = CompileCommand(
            file="/tmp/demo_project/src/main.c",
            directory="/tmp/demo_project",
            command="gcc -Wall -O2 -DDEBUG=1 -I./include -c src/main.c -o src/main.o",
            arguments=["gcc", "-Wall", "-O2", "-DDEBUG=1", "-I./include", "-c", "src/main.c", "-o", "src/main.o"]
        )
        
        print("\\n解析结果:")
        print(f"  编译器: {cmd.get_compiler()}")
        print(f"  标志: {cmd.get_flags()}")
        print(f"  宏定义: {cmd.get_defines()}")
        print(f"  包含路径: {cmd.get_include_paths()}")
    
    else:
        # 实际生成
        success = manager.generate_with_bear("make")
        if success:
            print("\\n编译数据库内容:")
            for cmd in manager.database.commands:
                print(f"\\n文件: {cmd.file}")
                print(f"  编译器: {cmd.get_compiler()}")
                print(f"  标志数: {len(cmd.get_flags())}")
                print(f"  宏定义: {cmd.get_defines()}")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(
        description="编译数据库管理器",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument("--demo", action="store_true", help="运行演示")
    parser.add_argument("--generate", type=str, help="生成编译数据库", metavar="BUILD_CMD")
    
    args = parser.parse_args()
    
    if args.generate:
        manager = CompilationDatabaseManager(".")
        if manager.generate_with_bear(args.generate):
            print("编译数据库生成成功")
        else:
            print("编译数据库生成失败")
    elif args.demo:
        demo_compilation_database()
    else:
        print("使用说明:")
        print("  --demo        运行演示")
        print("  --generate    指定构建命令生成编译数据库")
        print("\\n示例:")
        print("  bear -- make clean && bear -- make")
        print("  python -m src.compilation_db_manager --generate 'make'")
