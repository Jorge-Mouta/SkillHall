"""Check proposed or measured illustration rectangles without changing input."""
import argparse
import json
import math
from pathlib import Path


def numbers(values, count, positive):
    try:
        valid = (
            isinstance(values, list)
            and len(values) == count
            and all(type(value) in (int, float) and math.isfinite(value) for value in values)
            and all(value > 0 for value in values[-positive:])
        )
        if count == 4 and valid:
            valid = math.isfinite(values[0] + values[2]) and math.isfinite(values[1] + values[3])
        return valid
    except OverflowError:
        return False


def contains(outer, inner):
    ox, oy, ow, oh = outer
    ix, iy, iw, ih = inner
    return ox <= ix and oy <= iy and ix + iw <= ox + ow and iy + ih <= oy + oh


def intersects(first, second):
    ax, ay, aw, ah = first
    bx, by, bw, bh = second
    return max(ax, bx) < min(ax + aw, bx + bw) and max(ay, by) < min(ay + ah, by + bh)


def inspect_frame(frame):
    if not isinstance(frame, dict):
        return ["invalid-geometry"]
    size = frame.get("size")
    art = frame.get("art")
    protected = frame.get("protected")
    features = frame.get("features")
    if not (
        isinstance(frame.get("name"), str)
        and frame["name"].strip()
        and numbers(size, 2, 2)
        and numbers(art, 4, 2)
        and isinstance(protected, list)
        and all(numbers(rect, 4, 2) for rect in protected)
        and isinstance(features, list)
        and features
        and all(isinstance(item, dict) and isinstance(item.get("name"), str)
                and item["name"].strip() and numbers(item.get("rect"), 4, 2)
                and numbers(item.get("minimum"), 2, 2) for item in features)
    ):
        return ["invalid-geometry"]
    bounds = [0, 0, *size]
    errors = []
    if not contains(bounds, art):
        errors.append("art-containment")
    if any(not contains(bounds, rect) for rect in protected):
        errors.append("protected-containment")
    if any(intersects(art, rect) for rect in protected):
        errors.append("protected-intersection")
    for item in features:
        rect = item["rect"]
        if not contains(art, rect):
            errors.append("feature-containment")
        if any(actual < minimum for actual, minimum in zip(rect[2:], item["minimum"])):
            errors.append("feature-size")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--dry-run", action="store_true", help="Read-only mode (also the default)")
    args = parser.parse_args()
    try:
        data = json.loads(args.input.read_text(encoding="utf-8"))
        frames = data.get("frames") if isinstance(data, dict) else None
        if not isinstance(frames, list) or not frames:
            raise ValueError("frames must be a non-empty array")
        names = [frame.get("name") if isinstance(frame, dict) else None for frame in frames]
        if not all(isinstance(name, str) and name.strip() for name in names) or len(set(names)) != len(names):
            raise ValueError("frames must have unique non-empty names")
    except (OSError, ValueError) as error:
        print(json.dumps({"status": "FAIL", "error": str(error)}))
        return 1
    results = [{"frame": frame["name"], "violations": inspect_frame(frame)} for frame in frames]
    failed = any(result["violations"] for result in results)
    print(json.dumps({"status": "FAIL" if failed else "PASS", "frames": results}, indent=2))
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
