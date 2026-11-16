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
│   └── finalize.py
└── .gitignore
```



