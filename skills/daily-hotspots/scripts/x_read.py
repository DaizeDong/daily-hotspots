"""Read public X data using the shared market-intel provider."""
import importlib.util
import sys
from pathlib import Path

from lib import load_config
from verify_config import skills_root


def shared_module():
    path = Path(skills_root()) / "market-intel/scripts/x_source.py"
    if not path.is_file():
        raise RuntimeError("Install market-intel with the X source adapter")
    spec = importlib.util.spec_from_file_location("market_x_source", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def provider():
    return load_config()["sources"]["x"]["provider"]


if __name__ == "__main__":
    try:
        shared_module().cli(provider())
    except Exception as exc:
        sys.exit(f"X collection failed: {exc}")
