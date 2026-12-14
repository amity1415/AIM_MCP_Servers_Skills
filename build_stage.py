"""Copy one module's exact reference files into a learner directory (the emergency route).

    python build_stage.py 1 implementation/learner-mcplab
"""
import argparse
from pathlib import Path
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "implementation"))
from check import REFERENCE, STAGES, expand  # noqa: E402  (one list of files, shared with the checker)


def build(stage, destination):
    if destination == REFERENCE or REFERENCE in destination.parents:
        raise ValueError("choose a directory outside the reference project")
    for earlier in range(1, stage):
        for name in expand(STAGES[earlier]):
            if not (destination / name).is_file():
                raise ValueError(f"module {earlier} is incomplete: {name}")
    for name in expand(STAGES[stage]):
        target = destination / name
        if target.exists() and target.read_bytes() != (REFERENCE / name).read_bytes():
            raise ValueError(f"file differs: {name}. Save your draft separately before copying.")
    for name in expand(STAGES[stage]):
        target = destination / name
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(REFERENCE / name, target)
    print(f"Module {stage} files ready in {destination}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=STAGES, type=int)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    try:
        build(args.stage, args.directory.resolve())
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
