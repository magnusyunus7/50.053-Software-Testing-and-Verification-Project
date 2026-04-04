import os
import sys
import tempfile
import shutil
from pathlib import Path
from typing import List

def generate_from_grammar(g4_file: str, num_samples: int = 10, start_rule: str = None) -> List[str]:
    """
    Generate random valid inputs from any ANTLR4 .g4 grammar file.
    
    Args:
        g4_file (str): Path to your .g4 grammar file
        num_samples (int): How many strings to generate (default 10)
        start_rule (str): Name of the starting rule. If None, tries to auto-detect.
    
    Returns:
        List[str]: List of generated strings
    """
    g4_path = Path(g4_file).resolve()
    if not g4_path.exists():
        raise FileNotFoundError(f"Grammar file not found: {g4_path}")

    # Create temporary directory for generated code
    temp_dir = Path(tempfile.mkdtemp(prefix="g4_gen_"))

    try:
        # Step 1: Process the grammar
        print(f"Processing grammar: {g4_path.name} ...", end=" ")
        cmd_process = [
            "grammarinator-process",
            '"'+str(g4_path)+'"',
            "-o", str(temp_dir),
            "--no-actions",
            "--pep8"
        ]
        ret = os.system(" ".join(cmd_process))
        if ret != 0:
            raise RuntimeError("grammarinator-process failed")

        print("Done.")

        # Step 2: Find the generated generator file
        gen_files = list(temp_dir.glob("*Generator.py"))
        if not gen_files:
            raise RuntimeError("No generator file was created by grammarinator-process")

        generator_file = gen_files[0]
        grammar_name = generator_file.stem.replace("Generator", "")

        # Step 3: Import the generated generator
        sys.path.insert(0, str(temp_dir))
        exec(f"from {grammar_name}Generator import {grammar_name}Generator")
        GeneratorClass = locals()[f"{grammar_name}Generator"]

        # Step 4: Auto-detect start rule if not provided
        if start_rule is None:
            gen_instance = GeneratorClass()
            possible_rules = [name for name in dir(gen_instance)
                              if not name.startswith('_') and callable(getattr(gen_instance, name))]
            # Prefer lowercase rules (parser rules)
            start_rule = next((r for r in possible_rules if r[0].islower()), possible_rules[0] if possible_rules else None)

        if start_rule is None:
            raise RuntimeError("Could not detect start rule")

        print(f"Using start rule: '{start_rule}'")

        # Step 5: Generate samples
        gen = GeneratorClass()
        results = []

        print(f"Generating {num_samples} samples...\n")
        for i in range(num_samples):
            output = getattr(gen, start_rule)()   # Call the rule dynamically
            results.append(str(output).strip())

        return results

    finally:
        # Cleanup temporary directory
        shutil.rmtree(temp_dir, ignore_errors=True)