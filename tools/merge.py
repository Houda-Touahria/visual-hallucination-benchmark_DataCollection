import json
from pathlib import Path

from validate import main as validate


ROOT = Path(__file__).resolve().parent.parent
ANNOTATIONS_DIR = ROOT / "annotations"
OUTPUT_PATH = ANNOTATIONS_DIR / "merged.json"


def main():
    if validate():
        return 1

    merged_images = []
    merged_annotations = []
    merged_categories = []
    image_ids = {}
    category_ids = {}
    next_image_id = 1
    next_annotation_id = 1

    for annotations_path in sorted(ANNOTATIONS_DIR.glob("annotations_*.json")):
        team_code = annotations_path.stem[len("annotations_"):]
        try:
            with annotations_path.open(encoding="utf-8") as json_file:
                data = json.load(json_file)

            for image in data["images"]:
                image_key = (team_code, image["id"])
                image_ids[image_key] = next_image_id
                merged_image = dict(image)
                merged_image["id"] = next_image_id
                merged_images.append(merged_image)
                next_image_id += 1

            for category in data["categories"]:
                category_key = (team_code, category["id"])
                name = category["name"]
                if name not in category_ids:
                    category_ids[name] = len(category_ids) + 1
                    merged_category = dict(category)
                    merged_category["id"] = category_ids[name]
                    merged_categories.append(merged_category)
                category_ids[category_key] = category_ids[name]

            for annotation in data["annotations"]:
                image_key = (team_code, annotation["image_id"])
                category_key = (team_code, annotation["category_id"])
                if image_key not in image_ids:
                    raise ValueError(f"Unknown image id {annotation['image_id']!r}")
                if category_key not in category_ids:
                    raise ValueError(f"Unknown category id {annotation['category_id']!r}")

                merged_annotation = dict(annotation)
                merged_annotation["id"] = next_annotation_id
                merged_annotation["image_id"] = image_ids[image_key]
                merged_annotation["category_id"] = category_ids[category_key]
                merged_annotations.append(merged_annotation)
                next_annotation_id += 1
        except (json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
            print(f"Merge failed for {annotations_path.name}: {error}")
            return 1

    merged = {
        "images": merged_images,
        "annotations": merged_annotations,
        "categories": merged_categories,
    }
    with OUTPUT_PATH.open("w", encoding="utf-8") as json_file:
        json.dump(merged, json_file, indent=2)
        json_file.write("\n")
    print(f"Merged COCO annotations: {OUTPUT_PATH.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
