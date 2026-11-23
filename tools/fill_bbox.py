import argparse
import csv
import json
import math
import shutil
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
STATEMENTS_DIR = ROOT / "statements"
ANNOTATIONS_DIR = ROOT / "annotations"


def normalize_label(value):
    value = (value or "").strip().lower()
    if value == "true":
        return "True"
    if value == "false":
        return "False"
    return None


def member_files(directory, prefix, suffix):
    return {
        path.name[len(prefix):-len(suffix)]: path
        for path in directory.glob(f"{prefix}*{suffix}")
        if path.name.startswith(prefix)
    }


def load_boxes(path):
    with path.open(encoding="utf-8") as json_file:
        data = json.load(json_file)
    if not isinstance(data, dict):
        raise ValueError("COCO data must be a JSON object.")

    images = data.get("images")
    categories = data.get("categories")
    annotations = data.get("annotations")
    if not isinstance(images, list) or not isinstance(categories, list) or not isinstance(annotations, list):
        raise ValueError("COCO data must contain images, categories, and annotations lists.")

    image_names = {}
    for image in images:
        if not isinstance(image, dict) or "id" not in image or not isinstance(image.get("file_name"), str):
            raise ValueError("COCO images contain an invalid image record.")
        if image["id"] in image_names:
            raise ValueError(f"Duplicate COCO image id {image['id']!r}.")
        image_names[image["id"]] = image["file_name"]

    category_names = {}
    for category in categories:
        if not isinstance(category, dict) or "id" not in category or not isinstance(category.get("name"), str):
            raise ValueError("COCO categories contain an invalid category record.")
        if category["id"] in category_names:
            raise ValueError(f"Duplicate COCO category id {category['id']!r}.")
        category_names[category["id"]] = category["name"]

    boxes = {}
    for annotation in annotations:
        if not isinstance(annotation, dict):
            raise ValueError("COCO annotations contain an invalid annotation record.")
        try:
            file_name = image_names[annotation["image_id"]]
            category_name = category_names[annotation["category_id"]]
            bbox = annotation["bbox"]
        except KeyError as error:
            raise ValueError(f"COCO annotation references unknown id {error.args[0]!r}.") from error
        if not isinstance(bbox, list) or len(bbox) != 4:
            raise ValueError(f"Invalid bbox for {file_name!r}, {category_name!r}.")
        if any(
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            for value in bbox
        ):
            raise ValueError(f"Invalid bbox coordinates for {file_name!r}, {category_name!r}.")

        # COCO coordinates can be fractional; the CSV uses whole pixels.
        bbox_text = ",".join(str(int(round(value))) for value in bbox)
        boxes.setdefault((file_name, category_name), []).append(
            (bbox[2] * bbox[3], bbox_text, annotation.get("id"))
        )
    for candidates in boxes.values():
        candidates.sort(
            key=lambda candidate: (
                candidate[2] if isinstance(candidate[2], int) else 0,
            )
        )

    return boxes


def unused_box_problems(path, boxes, used_pairs):
    problems = []
    for pair, pair_boxes in sorted(boxes.items()):
        if pair not in used_pairs:
            for _, bbox, _ in pair_boxes:
                problems.append(
                    f"{path.name}: unused box for image/object {pair!r}: {bbox}."
                )
    return problems


def process_member(statements_path, annotations_path, force):
    problems = []
    skipped = []
    filled = 0
    replaced = 0
    used_pairs = set()
    mentioned_pairs = set()

    try:
        boxes = load_boxes(annotations_path)
    except (OSError, json.JSONDecodeError, ValueError, TypeError) as error:
        return filled, replaced, [f"{annotations_path.name}: {error}"], skipped

    try:
        with statements_path.open(newline="", encoding="utf-8-sig") as csv_file:
            reader = csv.DictReader(csv_file)
            fields = reader.fieldnames
            required = {"image_id", "object", "label", "bbox"}
            if not fields or not required.issubset(fields):
                missing = ", ".join(sorted(required - set(fields or [])))
                raise ValueError(f"{statements_path.name} is missing required columns: {missing}.")
            rows = list(reader)
    except (OSError, csv.Error, ValueError) as error:
        return filled, replaced, [str(error)], skipped

    changed = False
    for row in rows:
        normalized_label = normalize_label(row.get("label"))
        if normalized_label is not None and row.get("label") != normalized_label:
            row["label"] = normalized_label
            changed = True
        if "verifier_label" in row:
            normalized_verifier = normalize_label(row.get("verifier_label"))
            if normalized_verifier is not None:
                if row.get("verifier_label") != normalized_verifier:
                    row["verifier_label"] = normalized_verifier
                    changed = True
            elif not (row.get("verifier_label") or "").strip():
                row["verifier_label"] = ""

        pair = (
            (row.get("image_id") or "").strip(),
            (row.get("object") or "").strip(),
        )
        if pair in boxes:
            mentioned_pairs.add(pair)

    for line_number, row in enumerate(rows, start=2):
        label = normalize_label(row.get("label"))
        if label not in {"True", "False"}:
            problems.append(
                f"{statements_path.name}:{line_number}: cannot fill bbox because "
                f"label {row.get('label')!r} is not True or False."
            )
            continue

        pair = ((row.get("image_id") or "").strip(), (row.get("object") or "").strip())
        candidates = boxes.get(pair, [])
        if not candidates:
            message = (
                f"{statements_path.name}:{line_number}: no matching COCO box for "
                f"image/object {pair!r}; bbox left blank (label={label})."
            )
            if label == "True":
                problems.append(message)
            else:
                skipped.append(message)
            continue
        used_pairs.add(pair)

        existing_bbox = (row.get("bbox") or "").strip()
        if existing_bbox and not force:
            continue

        index_text = (row.get("bbox_index") or "").strip()
        if index_text.lower() == "all":
            selected_boxes = []
            for _, bbox_text, _ in candidates:
                selected_boxes.append(bbox_text)
            selected_bbox = ";".join(selected_boxes)
        elif index_text:
            try:
                index = int(index_text)
            except ValueError:
                problems.append(
                    f"{statements_path.name}:{line_number}: bbox_index must be "
                    "a positive integer."
                )
                continue
            if index < 1:
                problems.append(
                    f"{statements_path.name}:{line_number}: bbox_index must be "
                    "a positive integer."
                )
                continue
            if index > len(candidates):
                problems.append(
                    f"{statements_path.name}:{line_number}: bbox_index {index} "
                    f"is out of range; found {len(candidates)} box(es) for "
                    f"image/object {pair!r}."
                )
                continue
            selected_bbox = candidates[index - 1][1]
        else:
            _, selected_bbox, _ = max(candidates, key=lambda candidate: candidate[0])
            if len(candidates) > 1:
                problems.append(
                    f"{statements_path.name}:{line_number}: found "
                    f"{len(candidates)} boxes for image/object {pair!r}; "
                    f"using bbox {selected_bbox} (largest). Add bbox_index "
                    "to select a specific instance."
                )

        row["bbox"] = selected_bbox
        changed = True
        if existing_bbox:
            replaced += 1
        else:
            filled += 1

    problems.extend(
        unused_box_problems(annotations_path, boxes, used_pairs | mentioned_pairs)
    )

    if changed:
        backup_path = statements_path.with_suffix(statements_path.suffix + ".bak")
        temp_path = None
        try:
            shutil.copy2(statements_path, backup_path)
            with tempfile.NamedTemporaryFile(
                mode="w",
                newline="",
                encoding="utf-8-sig",
                dir=statements_path.parent,
                delete=False,
            ) as csv_file:
                temp_path = Path(csv_file.name)
                writer = csv.DictWriter(csv_file, fieldnames=fields)
                writer.writeheader()
                writer.writerows(rows)
            temp_path.replace(statements_path)
        except (OSError, csv.Error, ValueError) as error:
            if temp_path is not None and temp_path.exists():
                try:
                    temp_path.unlink()
                except OSError as cleanup_error:
                    problems.append(
                        f"{statements_path.name}: could not remove temporary file: "
                        f"{cleanup_error}"
                    )
            filled = 0
            replaced = 0
            if isinstance(error, OSError) and error.winerror in {5, 32}:
                problems.append(
                    f"{statements_path.name}: could not write CSV or backup "
                    "(the file is locked or in use); close it in editors "
                    f"and retry: {error}"
                )
            else:
                problems.append(
                    f"{statements_path.name}: could not write CSV or backup: {error}"
                )

    return filled, replaced, problems, skipped


def main():
    parser = argparse.ArgumentParser(
        description="Fill statement bboxes from matching COCO annotations."
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Replace already-filled bboxes for True and False rows.",
    )
    args = parser.parse_args()

    statement_files = member_files(STATEMENTS_DIR, "statements_", ".csv")
    annotation_files = member_files(ANNOTATIONS_DIR, "annotations_", ".json")
    codes = sorted(set(statement_files) | set(annotation_files))
    if not codes:
        print("No member statement or annotation files found.", file=sys.stderr)
        return 1

    total_filled = 0
    total_replaced = 0
    problems = []
    skipped = []
    for code in codes:
        statements_path = statement_files.get(code)
        annotations_path = annotation_files.get(code)
        if statements_path is None:
            problems.append(f"{code}: missing statements_{code}.csv.")
            if annotations_path is not None:
                try:
                    boxes = load_boxes(annotations_path)
                    problems.extend(unused_box_problems(annotations_path, boxes, set()))
                except (OSError, json.JSONDecodeError, ValueError, TypeError) as error:
                    problems.append(f"{annotations_path.name}: {error}")
            continue
        if annotations_path is None:
            problems.append(f"{code}: missing annotations_{code}.json.")
            continue

        filled, replaced, member_problems, member_skipped = process_member(
            statements_path, annotations_path, args.force
        )
        total_filled += filled
        total_replaced += replaced
        problems.extend(member_problems)
        skipped.extend(member_skipped)

    print(f"Rows filled: {total_filled}")
    print(f"Existing bboxes replaced: {total_replaced}")
    print(f"Rows without matching boxes: {len(skipped)}")
    for message in skipped:
        print(f"- {message}")
    print(f"Problems found: {len(problems)}")
    for problem in problems:
        print(f"- {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
