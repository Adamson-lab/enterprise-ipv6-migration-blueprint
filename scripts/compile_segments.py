import json
from pathlib import Path
import sys


def compile_requests(root: Path) -> dict:
    req_dir = root / "requests"
    gen_dir = root / "generated"
    gen_dir.mkdir(parents=True, exist_ok=True)

    compiled = []
    for req_path in sorted(req_dir.glob("*.json")):
        data = json.loads(req_path.read_text(encoding="utf-8"))
        seg_id = data["segment_id"]
        target = gen_dir / f"{seg_id}.tfvars.json"
        target.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        compiled.append(seg_id)
    return {"compiled_count": len(compiled), "segments": compiled}


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    out = compile_requests(root)
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
