import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
IMAGES_DIR = ROOT / "images"
STATEMENTS_DIR = ROOT / "statements"
ANNOTATIONS_DIR = ROOT / "annotations"


def normalize_label(value):
    value = (value or "").strip().lower()
    if value == "true":
        return "True"
    if value == "false":
        return "False"
    return None


def main():
    errors = []
    image_files = {
        (path.parent.name, path.name)
        for path in IMAGES_DIR.glob("*/*")
        if path.is_file() and path.name != ".gitkeep"
    }

    used_images = set()
    statement_count = 0
    true_count = 0
    false_count = 0
    verified_count = 0
    agreement_count = 0

    for statements_path in sorted(STATEMENTS_DIR.glob("statements_*.csv")):
        team_code = statements_path.stem[len("statements_"):]
        with statements_path.open(newline="", encoding="utf-8-sig") as csv_file:
            rows = list(csv.DictReader(csv_file))
        statement_count += len(rows)

        for line_number, row in enumerate(rows, start=2):
            image_id = row["image_id"].strip()
            raw_label = (row["label"] or "").strip()
            label = normalize_label(raw_label) or raw_label
            raw_verifier_label = (row["verifier_label"] or "").strip()
            verifier_label = normalize_label(raw_verifier_label)
            bbox = row["bbox"].strip()
            image_key = (team_code, image_id)
            used_images.add(image_key)

            if image_key not in image_files:
                errors.append(
                    f"{statements_path.name}:{line_number}: "
                    f"image {image_id!r} does not exist in images/{team_code}/."
                )

            if label not in {"True", "False"}:
                errors.append(f"{statements_path.name}:{line_number}: label must be True or False.")
            elif label == "True":
                true_count += 1
                if not bbox:
                    errors.append(f"{statements_path.name}:{line_number}: True statement must have a bbox.")
                if "bbox_index" in row:
                    bbox_index = row["bbox_index"].strip()
                    if bbox_index:
                        try:
                            if bbox_index.lower() != "all" and int(bbox_index) < 1:
                                raise ValueError
                        except ValueError:
                            errors.append(
                                f"{statements_path.name}:{line_number}: "
                                "bbox_index must be a positive integer."
                            )
            else:
                false_count += 1

            if row["difficulty"].strip() not in {"Easy", "Medium", "Hard"}:
                errors.append(
                    f"{statements_path.name}:{line_number}: "
                    "difficulty must be Easy, Medium, or Hard."
                )
            if row["ambiguity"].strip() not in {"Yes", "No"}:
                errors.append(
                    f"{statements_path.name}:{line_number}: ambiguity must be Yes or No."
                )

            # Unverified rows are excluded from the agreement calculation.
            if raw_verifier_label:
                if verifier_label not in {"True", "False"}:
                    errors.append(
                        f"{statements_path.name}:{line_number}: "
                        "verifier_label must be True or False when present."
                    )
                elif label in {"True", "False"}:
                    verified_count += 1
                    agreement_count += label == verifier_label

    for image_key in sorted(image_files - used_images):
        errors.append(
            f"Image {image_key[1]!r} in images/{image_key[0]}/ "
            "is not used in a statements CSV."
        )

    for annotations_path in sorted(ANNOTATIONS_DIR.glob("*.json")):
        team_code = (
            annotations_path.stem[len("annotations_"):]
            if annotations_path.stem.startswith("annotations_")
            else None
        )
        try:
            with annotations_path.open(encoding="utf-8") as json_file:
                annotations = json.load(json_file)
            for image in annotations["images"]:
                file_name = image["file_name"]
                exists = (
                    (team_code, file_name) in image_files
                    if team_code is not None
                    else any(name == file_name for _, name in image_files)
                )
                if not exists:
                    image_folder = f"images/{team_code}/" if team_code is not None else "images/*/"
                    errors.append(
                        f"{annotations_path.name}: image {file_name!r} "
                        f"does not exist in {image_folder}."
                    )
        except (json.JSONDecodeError, KeyError, TypeError) as error:
            errors.append(f"{annotations_path.name}: invalid COCO images list: {error}")

    agreement = f"{agreement_count / verified_count:.1%}" if verified_count else "N/A"
    print(f"Images: {len(image_files)}")
    print(f"Statements: {statement_count}")
    print(f"True: {true_count}")
    print(f"False: {false_count}")
    print(f"Verifier agreement: {agreement} ({verified_count} verified rows)")

    if errors:
        print(f"\nValidation failed with {len(errors)} error(s):")
        for error in errors:
            print(f"- {error}")
        return 1

    print("\nValidation passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
