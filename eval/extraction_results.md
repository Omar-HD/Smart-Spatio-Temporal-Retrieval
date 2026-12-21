# Extraction evaluation (Task 6) — verified results

Data: the corrected Reuters data from the December 20 integrated project,
with the targeted fixed-region cache/data repair documented below. The
numeric results are reproduced from the supplied annotations and stored data.
An AI-assisted reading review identified several annotation ambiguities (see below);
the team must confirm the labels and their criteria before calling the temporal
figures final. This script check alone cannot establish annotation quality or provenance.

Reproduce:

```bash
python eval/extraction_eval.py     # Member 1's evaluation (numbers below, part 1 and 2)
python eval/extraction_checks.py   # stability, strict normalisation, consistency checks
```

## 1. Geographic extraction vs Reuters `<PLACES>`

Random sample of 500 articles that have at least one PLACES label (seed 42).
Each PLACES code is mapped to a country name; predicted countries come from the
geocoded georeferences from title and body, optionally plus the dateline city
using a direct cache lookup (the existing evaluation protocol).
Micro-averaged over (article, country) pairs.

| Setting | Data | Precision | Recall | F1 |
|---|---|---|---|---|
| Title/body only | before the geocoding fix | 0.602 | 0.503 | 0.548 |
| Title/body only | **after the fix** | **0.656** | **0.511** | **0.574** |
| Title/body + dateline | before the geocoding fix | 0.720 | 0.951 | 0.820 |
| Title/body + dateline | **after the fix** | **0.758** | **0.951** | **0.844** |

Stability: three more random 500-article samples (seeds 1–3) give
P = 0.749–0.766, R = 0.945–0.954, F1 = 0.836–0.848 for title/body + dateline.

## 2. Temporal extraction and normalisation

### 2a. 50 articles in the supplied gold annotations (`eval/temporal_gold.json`, 90 gold expressions)

| Measure | Value |
|---|---|
| Expressions extracted in these articles | 70 |
| Detection precision | 61 / 70 = 0.87 |
| Detection recall | 61 / 90 = 0.68 |
| Detection F1 | 0.76 |
| Normalisation, lenient (extracted range inside the gold range) | 51 / 61 = 0.84 |
| Normalisation, same start date | 49 / 61 = 0.80 |
| Normalisation, strict (exact start and end) | 33 / 61 = 0.54 |

### 2b. 50 random extracted expressions with supplied marks (`eval/temporal_sample.csv`)

| Measure | Value |
|---|---|
| Marked correct (anchor date right) | 45 / 50 = 0.90 |
| Marked correct minus identified collapsed periods (diagnostic) | 33 / 50 = 0.66 |

The 12-row difference is months ("April", "OCTOBER 1986") and "last week" that
are stored as a single day. The hand marks accepted these because the anchor
date is right. The 33/50 diagnostic is not a second, independently
hand-verified strict accuracy score. Use 33/61 above for exact-range
normalisation among matched gold expressions.

## 3. Verification performed

- Reproduced geographic metrics on the fixed sample (seed 42); compared
  with the pre-fix dataset. The targeted region repair affects none of
  the 500 sampled articles, so these metrics remain unchanged.
- Reproduced temporal matching, detection, and normalisation counts from the
  existing 50-article gold file and checked that all 50 marked extracted
  expression rows match the stored corpus.
- The temporal comparison uses approximate surface-text matching (the existing
  evaluation protocol), not exact span matching.
- The checks validate numerical consistency; the team must independently
  verify the gold annotations and manual marks before formal submission.

### Annotation audit and review decisions

The supplied 50 gold articles and 50 marked expression contexts were read in
an AI-assisted review, and the following examples need human confirmation. No
existing human labels were overwritten. These are decisions about annotation
criteria, not evidence that the extractor is perfect.

| Article | Expression / issue | Recommended review |
|---|---|---|
| 18224 | Gold surface "May 29" denotes an entire four-week period | Prefer full surface "the four weeks ended May 29"; the 1987-05-02 to 1987-05-29 interval is correct. |
| 734, 7404, 16798, 20217 | Financial quarter headings omitted | State whether context-dependent fiscal-quarter shorthand is excluded unless its dates can be inferred. |
| 2978 | Seven months in fiscal 1986/87 | Confirm whether to annotate the seven-month interval (July 1986–January 1987) in addition to or instead of the fiscal-year surface. |
| 3193 | "a year before" in the marked sample refers to February data | February 1986 is a more specific context-based interval than an entire 1986 year. |
| 793 | "January" in an end-of-month context is stored as January 1 | Month identification is correct, but exact date/range is not. |
| 916, 8618 | "last week" stored as one date | Use one documented convention for week ranges, not an arbitrary single-day anchor. |
| 14403 | Contract month "April" | Decide whether contract maturities qualify; a month range is not a single day. |

Keep the 45/50 as the original mark count, not independently validated accuracy.
If human reviewers confirm changes to the gold or marks, recompute both scripts
and update the table. Shortcomings include fuzzy surface matching and lack of
an independently adjudicated second annotation.

## 4. Fixed-region inconsistency and repair

63 mentions of "Middle East" in 45 articles were incorrectly stored at
Baltimore, USA (39.30, -76.59). The earlier extractor also looked up the
fixed-region aliases case-sensitively.

The targeted repair uses one shared case-insensitive normalization table
for Middle East and Persian Gulf, updates their stored georeferences and
four cache entries, and preserves their original surface text. All 45 affected
articles use dateline representative geopoints, which are unchanged. Article
IDs, titles, bodies, timestamps, and temporal expressions are also unchanged.
The corrected Middle East representative point is (29.0, 41.0), with no
single country assigned because the region spans multiple countries.

`python src/repair_fixed_regions.py` previews the repair. Use `--apply` to
update the stored data, then rebuild the Elasticsearch index and upload the
cached vectors. `python eval/extraction_checks.py` verifies that no fixed-region
coordinate/cache inconsistencies remain. Other ambiguous geocoding and
temporal extraction errors remain limitations rather than claims of perfect
extraction quality.

## 5. Limitations for the report

Geography
- PLACES is an incomplete gold standard: countries that are mentioned correctly
  but not labelled count as false positives, so precision is underestimated.
  Labels can also be wrong: article 1 (dateline SALVADOR, the Brazilian city in
  Bahia) is labelled `el-salvador`.
- Recall comes mostly from the dateline: title/body extraction alone finds about half of
  the labelled countries.
- Historical borders: 1987 states are mapped to modern ones (USSR → Russia,
  West/East Germany → Germany). Mentions of Ukraine, Georgia or Belarus therefore
  do not match a `ussr` label.
- Geocoding errors in the body: "Western Europe", "Northern Europe" and
  "Emirates" → Belarus; "Va." (Virginia) → Vatican City; "Georgia" (often the US
  state) → the country Georgia; "Netherlands Antilles" → Curaçao.
- Bermuda and Guam are never returned as countries, so they cannot be matched.
- The sample only contains articles with at least one PLACES label.

Time
- Periods are often collapsed to their first day: months, "last week" and
  "the six months" become a single date (26 of 61 matched gold periods).
- Durations are tagged as dates: "13.9 years" and "eight-year" become 1987.
- Year guessing for dates without a year can go forwards: "December 30" in a
  February 1987 article became 1987-12-30 instead of 1986-12-30.
- Futures contract months ("April ended at 50.65 cents") are treated as dates.
- About a third of the gold expressions are missed (recall 0.68).
- The gold set is small (50 articles, 90 expressions; 16 articles have none),
  and there is no independent second-annotator agreement measurement.
