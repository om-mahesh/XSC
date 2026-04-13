import subprocess
import sys
from pathlib import Path

VENV = Path("/tmp/xsc_synth_venv")


def main() -> None:
    if not VENV.is_dir():
        subprocess.run([sys.executable, "-m", "venv", str(VENV)], check=True)
    pip = VENV / "bin" / "pip"
    subprocess.run([str(pip), "install", "open_pdks", "--quiet"], check=True)
    open_pdks = VENV / "bin" / "open_pdks"
    subprocess.run(
        [str(open_pdks), "--install-dir", "/tmp/sky130", "sky130"],
        check=True,
    )


if __name__ == "__main__":
    main()
