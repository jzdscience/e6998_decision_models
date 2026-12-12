"""Run the recovery CLI against a rehearsal world.

usage: python -I -B recover_node_runtime_runner.py SCRIPT PINS PINS_SHA256 {real|stub} COMMAND ARGS...

The rehearsal pins replace the production pins through main()'s keyword arguments (no CLI flag
exists for that). Both modes replace the free-disk probe, so a rehearsal never depends on the free
space of the machine running the tests; ``REHEARSAL_FREE_BYTES`` sets the reported value (default
1 TiB). ``stub`` also replaces the two frozen boundaries that need the real node files: StartLux-9B
metadata hashes and direct-matrix plans(), whose inputs embed the original /home paths and hashes.
``real`` runs both frozen functions unchanged, so on rehearsal data they must fail.
"""
import importlib.util
import os
import sys

DEFAULT_FREE_BYTES = 2**40


def install_stubs(tool, mode, environ):
    """Replace the host-dependent disk probe and, in ``stub`` mode, the two node-bound boundaries."""
    free = int(environ.get("REHEARSAL_FREE_BYTES", DEFAULT_FREE_BYTES))
    tool.free_bytes = lambda path: free
    if mode == "stub":
        original = tool.Matrix.__init__

        def init(self, checkout):
            original(self, checkout)
            self.size._verify_model_metadata = lambda path: None
            self.runtime.plans = lambda dirs, output: ({"source_dirs": dirs, "rehearsal_stub": True}, {}, {})

        tool.Matrix.__init__ = init
    elif mode != "real":
        raise SystemExit(f"unknown mode {mode}")


def main():
    script, pins, sha, mode, argv = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5:]
    spec = importlib.util.spec_from_file_location("recover_node_runtime_under_test", script)
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    install_stubs(tool, mode, os.environ)
    raise SystemExit(tool.main(argv, pins_path=pins, pins_sha256=sha))


if __name__ == "__main__":
    main()
