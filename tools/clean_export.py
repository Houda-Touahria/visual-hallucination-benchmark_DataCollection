import argparse
import json
import re
import shutil
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
FILENAME_PATTERN = re.compile(
    r"^(.+?)_(jpg|jpeg|png)\.rf\.[0-9a-f]+\.(jpg|jpeg|png)$"
)


def restore_filename(file_name):
    match = FILENAME_PATTERN.fullmatch(file_name)
    if match is None:
        return file_name
    return f"{match.group(1)}.{match.group(2)}"


def clean_annotations(data, code):
    if not isinstance(data, dict):
        raise ValueError("COCO JSON must contain a JSON object.")

    for key in ("images", "annotations", "categories"):
        if not isinstance(data.get(key), list):
            raise ValueError(f"COCO JSON must contain a {key} list.")

    filenames = set()
    image_ids = set()
    for image in data["images"]:
        if not isinstance(image, dict) or not isinstance(image.get("file_name"), str):
            raise ValueError("COCO JSON contains an image without a valid file_name.")
        image["file_name"] = restore_filename(image["file_name"])
        if image["file_name"] in filenames:
            raise ValueError(f"Duplicate image filename after cleanup: {image['file_name']!r}.")
        filenames.add(image["file_name"])
        if not isinstance(image.get("id"), int):
            raise ValueError("COCO JSON contains an image without a valid id.")
        image_ids.add(image["id"])

    kept_images = [
        image
        for image in data["images"]
        if image["file_name"].startswith(f"{code}_")
    ]
    skipped_images = len(data["images"]) - len(kept_images)
    if not kept_images:
        raise ValueError(
            f"No images match code {code!r}; expected file names starting with {code + '_'!r}."
        )

    kept_image_ids = {image["id"] for image in kept_images}

    category_ids = set()
    for category in data["categories"]:
        if not isinstance(category, dict) or not isinstance(category.get("id"), int):
            raise ValueError("COCO JSON contains a category without a valid id.")
        category_ids.add(category["id"])

    used_category_ids = set()
    kept_annotations = []
    for annotation in data["annotations"]:
        if not isinstance(annotation, dict) or not isinstance(
            annotation.get("category_id"), int
        ):
            raise ValueError("COCO JSON contains an annotation without a valid category_id.")
        if not isinstance(annotation.get("image_id"), int):
            raise ValueError("COCO JSON contains an annotation without a valid image_id.")
        if annotation["image_id"] not in image_ids:
            raise ValueError(
                f"Annotation references unknown image id {annotation['image_id']}."
            )
        category_id = annotation["category_id"]
        if category_id not in category_ids:
            raise ValueError(f"Annotation references unknown category id {category_id}.")
        if annotation["image_id"] in kept_image_ids:
            kept_annotations.append(annotation)
            used_category_ids.add(category_id)

    data["categories"] = [
        category
        for category in data["categories"]
        if category["id"] in used_category_ids
    ]
    data["images"] = kept_images
    data["annotations"] = kept_annotations
    return data, skipped_images


def main():
    parser = argparse.ArgumentParser(
        description="Clean a Roboflow COCO export and restore original filenames."
    )
    parser.add_argument("export", type=Path, help="Path to _annotations.coco.json")
    parser.add_argument("code", help="Team code used in the output filename")
    args = parser.parse_args()

    if re.fullmatch(r"[A-Za-z0-9_-]+", args.code) is None:
        parser.error("CODE may contain only letters, numbers, underscores, and hyphens.")

    try:
        with args.export.open(encoding="utf-8") as json_file:
            data, skipped_images = clean_annotations(json.load(json_file), args.code)

        output_path = ROOT / "annotations" / f"annotations_{args.code}.json"
        output_path.parent.mkdir(parents=True, exist_ok=True)
        if output_path.exists():
            shutil.copy2(output_path, output_path.with_suffix(output_path.suffix + ".bak"))

        with output_path.open("w", encoding="utf-8") as json_file:
            json.dump(data, json_file, indent=2)
            json_file.write("\n")
    except (OSError, json.JSONDecodeError, ValueError) as error:
        print(f"Export cleanup failed: {error}", file=sys.stderr)
        return 1

    category_names = {
        category["id"]: category.get("name", str(category["id"]))
        for category in data["categories"]
    }
    box_counts = {}
    for annotation in data["annotations"]:
        category_id = annotation["category_id"]
        box_counts[category_id] = box_counts.get(category_id, 0) + 1

    print(f"Images: {len(data['images'])}")
    print(f"Images from other members skipped: {skipped_images}")
    print(f"Annotations: {len(data['annotations'])}")
    print("Boxes per category:")
    for category_id, name in category_names.items():
        print(f"  {name} (id {category_id}): {box_counts[category_id]}")
    print(f"Output: {output_path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
