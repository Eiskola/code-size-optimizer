#!/usr/bin/env python3
"""
Test script to verify the compilation database loading fix.
"""

import sys
import os

# Add the project root to Python path
sys.path.insert(0, os.path.abspath('.'))

# Import only what we need
from src.compilation_db_manager import CompilationDatabaseManager

def test_compilation_db_loading():
    """Test that the compilation database can be loaded correctly."""
    print("Testing compilation database loading...")
    
    # Create a test compile_commands.json in a temporary directory
    import tempfile
    import json
    
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create a standard compile_commands.json format (list of commands)
        compile_commands = [
            {
                "file": "src/main.c",
                "directory": tmpdir,
                "command": "clang -c src/main.c -o src/main.o",
                "arguments": ["clang", "-c", "src/main.c", "-o", "src/main.o"]
            },
            {
                "file": "src/utils.c",
                "directory": tmpdir,
                "command": "clang -c src/utils.c -o src/utils.o",
                "arguments": ["clang", "-c", "src/utils.c", "-o", "src/utils.o"]
            }
        ]
        
        # Write the standard format (list)
        compile_commands_path = os.path.join(tmpdir, "compile_commands.json")
        with open(compile_commands_path, "w") as f:
            json.dump