import os
import subprocess
import sys

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))

CMDS = [
    [sys.executable, "generate_synthetic_data.py", "--minimal", "500"],
    [sys.executable, "reviews_sentiment.py"],
    [sys.executable, "demand_forecasting_model.py", "--horizon", "6"],
    [sys.executable, "menu_optimization_model.py"],
    [sys.executable, "pricing_optimization_model.py"],
    [sys.executable, "price_comparison_model.py"],
    [sys.executable, "waste_optimization_model.py"],
    [sys.executable, "ops_pack_exporter.py"],
]


def run_all():
    print("🚀 Running full pipeline...")
    for cmd in CMDS:
        print(f"\n▶️  {' '.join(cmd)}")
        proc = subprocess.run(cmd, cwd=PROJECT_DIR, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        print(proc.stdout)
        if proc.returncode != 0:
            print(f"❌ Step failed: {' '.join(cmd)}")
            sys.exit(proc.returncode)
    print("\n✅ All steps completed. Ops Pack.xlsx generated.")


if __name__ == "__main__":
    run_all()
