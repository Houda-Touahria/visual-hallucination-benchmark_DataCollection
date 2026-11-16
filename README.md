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
│   └── finalize.py
└── .gitignore
```

## Tools

- `fill_bbox.py` fills missing true-statement boxes from COCO annotations.
- `validate.py` checks the source data for errors.
- `merge.py` validates and combines the team files.
- `finalize.py` creates the numbered dataset in `final/`.

Run `fill_bbox.py`, then `merge.py`, then `finalize.py`.

