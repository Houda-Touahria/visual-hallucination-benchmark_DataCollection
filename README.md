# Visual hallucination benchmark

This dataset evaluates visual object-existence judgments using true/false statements about original photos taken by the team.

## Folder structure

```text
visual-hallucination-benchmark/
├── images/
│   ├── BH/
│   ├── TH/
│   ├── ZL/
│   └── GA/
├── statements/
│   ├── statements_BH.csv
│   ├── statements_TH.csv
│   ├── statements_ZL.csv
│   └── statements_GA.csv
├── annotations/
│   ├── annotations_BH.json
│   ├── annotations_TH.json
│   ├── annotations_ZL.json
│   └── annotations_GA.json
├── annotation_guide.md     # Collection and annotation rules
├── README.md
├── tools/
│   ├── validate.py
│   ├── merge.py
│   ├── fill_bbox.py
│   ├── clean_export.py
│   └── finalize.py
└── .gitignore
```

Run from the repo root, in this order:

```
python tools/clean_export.py <path to _annotations.coco.json> <CODE>
python tools/fill_bbox.py
python tools/validate.py
python tools/merge.py
python tools/finalize.py
```


## Tools

- `fill_bbox.py` fills missing boxes for true and false statements from matching COCO annotations, and reports rows without matching boxes.
- `preview_bboxes.py` creates an HTML view to inspect CSV boxes and COCO boxes beside the images.
- `clean_export.py` cleans Roboflow COCO exports.
- `validate.py` checks the source data for errors.
- `merge.py` validates and combines the team files.
- `finalize.py` creates the numbered dataset in `final/`.

Run `fill_bbox.py`, then `merge.py`, then `finalize.py`.

For images containing multiple objects of the same class, add an optional
`bbox_index` column to the statements CSV. Set it to `1`, `2`, and so on for
the matching Roboflow boxes in annotation-ID order. Set `bbox_index` to `all`
for a statement such as "There are chairs": the code stores each matching chair
as a separate box, separated by semicolons. For example:
`120,200,80,190;410,180,75,200`. Preview the result with:

```
python tools/preview_bboxes.py BH --open
```

