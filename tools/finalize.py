import argparse
import csv
import json
import random
import shutil
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
IMAGES_DIR = ROOT / "images"
STATEMENTS_PATH = ROOT / "statements_all.csv"
ANNOTATIONS_PATH = ROOT / "annotations_all.json"
OUTPUT_DIR = ROOT / "final"
SHUFFLE_SEED = 42


def normalize_label(value):
    value = (value or "").strip().lower()
    if value == "true":
        return "True"
    if value == "false":
        return "False"
    return None


def collect_images(shuffle):
    images = sorted(
        (
            path
            for folder in IMAGES_DIR.iterdir()
            if folder.is_dir()
            for path in folder.iterdir()
            if path.is_file() and path.name != ".gitkeep"
        ),
        key=lambda path: (path.parent.name, path.name),
    )
    if shuffle:
        random.Random(SHUFFLE_SEED).shuffle(images)

    names = [path.name for path in images]
    if len(names) != len(set(names)):
        raise ValueError("Image filenames must be unique across images/*/.")
    return images


def read_inputs(mapping):
    with STATEMENTS_PATH.open(newline="", encoding="utf-8-sig") as csv_file:
        reader = csv.DictReader(csv_file)
        if not reader.fieldnames or "image_id" not in reader.fieldnames:
            raise ValueError(f"{STATEMENTS_PATH.name} must contain an image_id column.")
        statement_fields = reader.fieldnames
        statements = list(reader)
    for row in statements:
        if "label" in row:
            row["label"] = normalize_label(row["label"]) or row["label"]
        if "verifier_label" in row:
            verifier_label = normalize_label(row["verifier_label"])
            row["verifier_label"] = verifier_label or ""

    for row_number, row in enumerate(statements, start=2):
        image_name = (row.get("image_id") or "").strip()
        if image_name not in mapping:
            raise ValueError(
                f"{STATEMENTS_PATH.name}:{row_number}: image {image_name!r} "
                "is missing from the image mapping."
            )
        row["image_id"] = mapping[image_name]

    with ANNOTATIONS_PATH.open(encoding="utf-8") as json_file:
        annotations = json.load(json_file)
    if not isinstance(annotations, dict) or not isinstance(annotations.get("images"), list):
        raise ValueError(f"{ANNOTATIONS_PATH.name} must contain an images list.")

    coco_ids = {}
    for image in annotations["images"]:
        if not isinstance(image, dict):
            raise ValueError(f"{ANNOTATIONS_PATH.name} contains an invalid image record.")
        old_name = image.get("file_name")
        if not isinstance(old_name, str) or old_name not in mapping:
            raise ValueError(
                f"{ANNOTATIONS_PATH.name}: image {old_name!r} "
                "is missing from the image mapping."
            )
        old_id = image.get("id")
        if old_id in coco_ids:
            raise ValueError(f"{ANNOTATIONS_PATH.name}: duplicate image id {old_id!r}.")
        image["file_name"] = mapping[old_name]
        new_id = int(Path(mapping[old_name]).stem)
        coco_ids[old_id] = new_id
        image["id"] = new_id

    if not isinstance(annotations.get("annotations"), list):
        raise ValueError(f"{ANNOTATIONS_PATH.name} must contain an annotations list.")
    for annotation in annotations["annotations"]:
        if not isinstance(annotation, dict):
            raise ValueError(f"{ANNOTATIONS_PATH.name} contains an invalid annotation record.")
        old_id = annotation.get("image_id")
        if old_id not in coco_ids:
            raise ValueError(
                f"{ANNOTATIONS_PATH.name}: annotation references unknown image id "
                f"{old_id!r}."
            )
        annotation["image_id"] = coco_ids[old_id]

    return statement_fields, statements, annotations


def write_outputs(images, mapping, statement_fields, statements, annotations, png):
    output_images = OUTPUT_DIR / "images"
    output_images.mkdir(parents=True, exist_ok=True)

    if png:
        try:
            from PIL import Image
        except ImportError as error:
            raise RuntimeError("PNG conversion requires Pillow; install it and retry.") from error

    for source in images:
        destination = output_images / mapping[source.name]
        if png:
            with Image.open(source) as image:
                image.save(destination, format="PNG")
        else:
            shutil.copy2(source, destination)

    with (OUTPUT_DIR / "mapping.csv").open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.writer(csv_file)
        writer.writerow(["old_name", "new_name"])
        writer.writerows((image.name, mapping[image.name]) for image in images)

    with (OUTPUT_DIR / "statements.csv").open(
        "w", newline="", encoding="utf-8-sig"
    ) as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=statement_fields)
        writer.writeheader()
        writer.writerows(statements)

    with (OUTPUT_DIR / "annotations.json").open("w", encoding="utf-8") as json_file:
        json.dump(annotations, json_file, indent=2)
        json_file.write("\n")


def main():
    parser = argparse.ArgumentParser(description="Create the final benchmark dataset.")
    parser.add_argument("--shuffle", action="store_true", help="Shuffle images with a fixed seed.")
    parser.add_argument("--png", action="store_true", help="Convert output images to PNG.")
    args = parser.parse_args()

    try:
        images = collect_images(args.shuffle)
        extension = ".png" if args.png else ".jpg"
        width = max(3, len(str(len(images))))
        mapping = {
            image.name: f"{index:0{width}d}{extension}"
            for index, image in enumerate(images, start=1)
        }
        statement_fields, statements, annotations = read_inputs(mapping)
        write_outputs(images, mapping, statement_fields, statements, annotations, args.png)
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        json.JSONDecodeError,
        csv.Error,
        RuntimeError,
    ) as error:
        print(f"Finalize failed: {error}", file=sys.stderr)
        return 1

    print(f"Images: {len(images)}")
    print(f"Statements: {len(statements)}")
    print(f"Annotations: {len(annotations['annotations'])}")
    print(f"Output: {OUTPUT_DIR.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
