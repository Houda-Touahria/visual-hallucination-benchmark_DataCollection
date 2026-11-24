# Annotation guide

- Use only original photos taken by our team. Do not use screenshots or downloaded images.
- Name each image with its team code and a number, such as `BH_001.jpg`, `TH_001.jpg`, `ZL_001.jpg`, or `GA_001.jpg`. Store it in `images/<code>/`.
- Write no less than 3 statements per image: 2 true and 1 false.
- False statements must be plausible for the scene and false. The referenced object may still be visible when the false claim is about one of its attributes or state.
- Set difficulty as Easy (clear and large), Medium (small or partly occluded), or Hard (heavily occluded or confusable).
- Record a visible referenced object's bounding box as `x,y,w,h` in pixels (COCO format), regardless of whether the statement is true or false. Leave `bbox` empty only when no matching object box exists in the COCO annotations; the label describes statement truth, while the bbox marks the object's location.
- The box-filling tool uses all COCO boxes matching a statement's image and object by default, ordered by annotation ID and separated by semicolons. To select a single instance instead, add a `bbox_index` column and set it to `1`, `2`, and so on; the bbox preview shows these numbers on the blue COCO boxes. Use `all` to explicitly include every matching box.
