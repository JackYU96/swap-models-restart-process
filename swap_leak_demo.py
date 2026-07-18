#!/usr/bin/env python3
"""Demonstrates that "releasing" a llama.cpp model on Metal does not return
its memory to the OS while the process lives.

Usage:
    python3 swap_leak_demo.py /path/to/model_a.gguf /path/to/model_b.gguf

Watch the footprint column: after `del llm` + gc the number barely moves,
and loading model B stacks on top of model A's wired pages. On a machine
without enough headroom for BOTH models this is the exact sequence that
starves userspace and ends in a watchdog kernel panic — do the math for
your RAM before running.

Requires: pip install llama-cpp-python psutil
"""
import gc
import sys
import time

import psutil
from llama_cpp import Llama

def footprint_mb() -> float:
    # RSS understates wired Metal buffers a little, but the trend is what
    # matters here. Cross-check with Activity Monitor's "Memory" column.
    return psutil.Process().memory_info().rss / 1024 / 1024

def report(stage: str) -> None:
    time.sleep(1.0)  # let allocations settle
    print(f"{stage:<38} {footprint_mb():>10.0f} MB")

def main() -> None:
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    path_a, path_b = sys.argv[1], sys.argv[2]

    report("baseline")

    llm = Llama(model_path=path_a, n_ctx=4096, n_gpu_layers=-1, verbose=False)
    report(f"loaded A ({path_a.rsplit('/', 1)[-1]})")

    del llm
    gc.collect()
    report("del A + gc.collect()  <- watch this")

    llm = Llama(model_path=path_b, n_ctx=4096, n_gpu_layers=-1, verbose=False)
    report(f"loaded B ({path_b.rsplit('/', 1)[-1]})")

    print("\nIf the third line were honest, it would be back near baseline.")
    print("It isn't. The only reliable release is the end of this process.")

if __name__ == "__main__":
    main()
