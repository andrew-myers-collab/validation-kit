"""Write the synthetic sample data set. Usage: python scripts/make_sample_data.py [OUT_DIR]"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from vkit.sample import write_extra_sample_data, write_sample_data  # noqa: E402

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "sample_data")
    for path in write_sample_data(out).values():
        print(f"wrote {path}")
    for path in write_extra_sample_data(out).values():
        print(f"wrote {path}")
