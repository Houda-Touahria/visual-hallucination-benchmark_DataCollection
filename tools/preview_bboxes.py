import argparse
import csv
import html
import json
import webbrowser
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
STATEMENTS_DIR = ROOT / "statements"
ANNOTATIONS_DIR = ROOT / "annotations"
IMAGES_DIR = ROOT / "images"
OUTPUT_DIR = ROOT / "preview"


def load_annotations(path):
    with path.open(encoding="utf-8") as json_file:
        data = json.load(json_file)

    image_sizes = {
        image["id"]: (image["file_name"], image["width"], image["height"])
        for image in data["images"]
    }
    category_names = {
        category["id"]: category["name"]
        for category in data["categories"]
    }
    boxes = {}
    for annotation in data["annotations"]:
        file_name, width, height = image_sizes[annotation["image_id"]]
        boxes.setdefault(file_name, []).append(
            (
                category_names[annotation["category_id"]],
                annotation["bbox"],
                width,
                height,
                annotation.get("id"),
            )
        )
    for annotations in boxes.values():
        annotations.sort(
            key=lambda annotation: (
                annotation[0],
                annotation[4] if isinstance(annotation[4], int) else 0,
            )
        )
    return boxes


def box_style(box, width, height, css_class):
    x, y, box_width, box_height = box
    return (
        f'<div class="box {css_class}" '
        f'style="left:{x / width * 100:.4f}%;top:{y / height * 100:.4f}%;'
        f'width:{box_width / width * 100:.4f}%;height:{box_height / height * 100:.4f}%"></div>'
    )


def preview_member(code, open_browser):
    statements_path = STATEMENTS_DIR / f"statements_{code}.csv"
    annotations_path = ANNOTATIONS_DIR / f"annotations_{code}.json"
    if not statements_path.exists():
        raise ValueError(f"Missing {statements_path.name}.")
    if not annotations_path.exists():
        raise ValueError(f"Missing {annotations_path.name}.")

    coco_boxes = load_annotations(annotations_path)
    csv_boxes = {}
    image_names = set()
    with statements_path.open(newline="", encoding="utf-8") as csv_file:
        for row in csv.DictReader(csv_file):
            image_name = (row.get("image_id") or "").strip()
            if not image_name:
                continue
            image_names.add(image_name)
            if (row.get("label") or "").strip() == "True":
                bbox_text = (row.get("bbox") or "").strip()
                if bbox_text:
                    csv_boxes.setdefault(image_name, []).append(
                        (
                            (row.get("object") or "").strip(),
                            bbox_text,
                            (row.get("bbox_index") or "").strip(),
                        )
                    )

    cards = []
    for image_name in sorted(image_names):
        image_path = IMAGES_DIR / code / image_name
        if not image_path.exists():
            cards.append(
                f'<section><h2>{html.escape(image_name)}</h2>'
                f'<p class="missing">Image not found: {html.escape(str(image_path))}</p></section>'
            )
            continue

        annotations = coco_boxes.get(image_name, [])
        if annotations:
            _, _, width, height, _ = annotations[0]
        else:
            width = height = 1

        overlays = []
        category_indexes = {}
        for category, bbox, _width, _height, _annotation_id in annotations:
            width, height = _width, _height
            category_indexes[category] = category_indexes.get(category, 0) + 1
            overlays.append(
                box_style(bbox, width, height, "coco")
                + f'<span class="label coco-label">'
                + html.escape(f"{category} [{category_indexes[category]}]")
                + "</span>"
            )

        for object_name, bbox_text, bbox_index in csv_boxes.get(image_name, []):
            for part_index, bbox_part in enumerate(bbox_text.split(";"), start=1):
                try:
                    bbox = [float(value.strip()) for value in bbox_part.split(",")]
                except ValueError:
                    continue
                if len(bbox) != 4:
                    continue
                csv_label = object_name
                if bbox_index:
                    csv_label = f"{object_name} [{bbox_index}]"
                    if bbox_index.lower() != "all":
                        csv_label = f"{object_name} [{bbox_index}]"
                    else:
                        csv_label = f"{object_name} [{part_index}]"
                overlays.append(
                    box_style(bbox, width, height, "csv")
                    + f'<span class="label csv-label">'
                    + html.escape(csv_label)
                    + "</span>"
                )

        image_uri = f"../images/{code}/{image_name}"
        cards.append(
            f'<section class="card">'
            f'<h2>{html.escape(image_name)}</h2>'
            f'<div class="image-wrap">'
            f'<img src="{html.escape(image_uri)}" alt="{html.escape(image_name)}">'
            f'{"".join(overlays)}'
            f'</div></section>'
        )

    page = f"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<title>Bbox preview - {html.escape(code)}</title>
<style>
body {{ font-family: sans-serif; margin: 20px; background: #f3f3f3; }}
.legend {{ background: white; border-radius: 8px; padding: 10px 14px; margin-bottom: 16px; }}
.swatch {{ display: inline-block; width: 14px; height: 14px; margin: 0 4px 0 12px; vertical-align: middle; }}
.coco-swatch {{ background: rgba(30, 144, 255, .25); border: 3px solid #1e90ff; }}
.csv-swatch {{ background: rgba(0, 180, 75, .20); border: 3px solid #00b44b; }}
.card {{ background: white; border-radius: 8px; padding: 12px; margin-bottom: 20px; }}
.image-wrap {{ position: relative; display: inline-block; max-width: 100%; }}
.image-wrap img {{ display: block; max-width: 960px; max-height: 960px; width: auto; height: auto; }}
.box {{ position: absolute; box-sizing: border-box; pointer-events: none; }}
.box.coco {{ z-index: 1; border: 5px dashed #1e90ff; background: rgba(30, 144, 255, .06); }}
.box.csv {{ z-index: 2; border: 3px solid #00b44b; background: rgba(0, 180, 75, .04); }}
.label {{ position: absolute; color: white; padding: 2px 5px; font-size: 12px; }}
.coco-label {{ background: #1e90ff; left: 0; bottom: 0; }}
.csv-label {{ background: #00b44b; right: 0; top: 0; }}
.missing {{ color: #b00020; }}
</style>
</head>
<body>
<h1>Bbox preview: {html.escape(code)}</h1>
<div class="legend">
<span class="swatch coco-swatch"></span>COCO annotation
<span class="swatch csv-swatch"></span>CSV True-row bbox
</div>
{"".join(cards)}
</body>
</html>
"""

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_path = OUTPUT_DIR / f"bboxes_{code}.html"
    output_path.write_text(page, encoding="utf-8")
    print(output_path)
    if open_browser:
        webbrowser.open(output_path.as_uri())


def main():
    parser = argparse.ArgumentParser(description="Preview CSV True bboxes and COCO annotations.")
    parser.add_argument("code", nargs="?", help="Member code, for example BH")
    parser.add_argument("--open", action="store_true", dest="open_browser", help="Open previews in a browser.")
    args = parser.parse_args()

    codes = [args.code.upper()] if args.code else sorted(
        path.stem[len("statements_"):]
        for path in STATEMENTS_DIR.glob("statements_*.csv")
    )
    try:
        for code in codes:
            preview_member(code, args.open_browser)
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
        print(f"Preview failed: {error}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
