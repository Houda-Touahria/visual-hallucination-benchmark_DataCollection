# Annotation guide

- Use only original photos taken by our team. Do not use screenshots or downloaded images.
- Name each image with its team code and a number, such as `BH_001.jpg`, `TH_001.jpg`, `ZL_001.jpg`, or `GA_001.jpg`. Store it in `images/<code>/`.
- Write no less than 3 statements per image: 2 true and 1 false.
- A false object must be plausible for the scene and truly absent from the photo.
- Set difficulty as Easy (clear and large), Medium (small or partly occluded), or Hard (heavily occluded or confusable).
- Set ambiguity to Yes when two reasonable people could disagree; otherwise use No.
- For true statements, record the object's bounding box as `x,y,w,h` in pixels (COCO format). Leave `bbox` empty for false statements.
- If an image contains multiple objects of the same class, add a `bbox_index` column. Number the matching boxes in COCO annotation-ID order: `1`, `2`, and so on. The bbox preview shows these numbers on the blue COCO boxes. Use `all` when one statement refers to all instances, such as "There are chairs"; the `bbox` column contains one separate COCO box per chair, separated by semicolons.
