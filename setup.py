# -*- coding: utf-8 -*-
"""
项目安装配置脚本
Setup Configuration Script

提供项目的安装、打包和分发功能。
"""

from setuptools import setup, find_packages
import os

# 读取README内容作为长描述
with open("README.md", "r", encoding="utf-8") as f:
    long_description = f.read()

# 读取版本号
with open("VERSION.txt", "r", encoding="utf-8") as f:
    version = f.read().strip()

setup(
    name="code_size_optimizer",
    version=version,
    author="MiniMax Agent",
    author_email="example@example.com",
    description="AI驱动的代码体积优化器 - AI-Driven Code Size Optimizer",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/example/code_size_optimizer",
    packages=find_packages(where="src"),
    package_dir={"": "src"},
    python_requires=">=3.8",
    install_requires=[
        "pyyaml>=6.0",
        "llvmlite>=0.40.0",
        "numpy>=1.24.0",
        "scipy>=1.10.0",
        "scikit-learn>=1.2.0",
        "xgboost>=1.7.0",
        "optuna>=3.0.0",
        "psutil>=5.9.0",
        "tqdm>=4.65.0",
        "pandas>=2.0.0",
        "matplotlib>=3.7.0",
    ],
    extras_require={
        "dev": [
            "pytest>=7.0.0",
            "black>=23.0.0",
            "flake8>=6.0.0",
            "mypy>=1.0.0",
            "sphinx>=6.0.0",
        ],
        "ml": [
            "torch>=2.0.0",
            "tensorflow>=2.12.0",
        ],
        "rl": [
            "stable-baselines3>=2.0.0",
            "gymnasium>=0.28.0",
        ]
    },
    entry_points={
        "console_scripts": [
            "code-size-optimizer=src.main:main",
        ],
    },
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Intended Audience :: Developers",
        "Intended Audience :: Science/Research",
        "Topic :: Scientific/Engineering :: Artificial Intelligence",
        "Topic :: Software Development :: Compilers",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
    ],
    keywords=[
        "compiler", "optimization", "code-size", "llvm",
        "machine-learning", "artificial-intelligence",
        "spec2006", "clang", "static-analysis"
    ],
    project_urls={
        "Bug Reports": "https://github.com/example/code_size_optimizer/issues",
        "Source": "https://github.com/example/code_size_optimizer",
        "Documentation": "https://code_size_optimizer.readthedocs.io/",
    },
)
