# Scoring methodology

Documentation health is a reproducible indicator from 0 to 100. It measures documentation completeness
only. It does not measure code quality, correctness or security.

## Default weights

| Metric | Weight | Rule |
| --- | --- | --- |
| Public symbol documentation coverage | 30% | Percentage of public classes, functions and methods that have a source-authored docstring. Private names (`_name`) and dunder methods are excluded. |
| Essential documentation sections | 20% | Five checks: README present, installation section or install command in README, usage/example section, project structure/architecture/API section, license file. Score = passed checks / 5. |
| Parameter and return documentation | 15% | For public functions and methods: every parameter except `self`/`cls` must be described (Google `Args:`/`Parameters:` section, Sphinx `:param name:`, or JSDoc/Javadoc `@param name`). Returns must be documented (`Returns:`/`:returns:`/`@returns`) only when the function has a return type annotation other than `None`, `void`, `NoReturn` or `Never`. Score = met requirements / total requirements. |
| Link integrity | 15% | All relative Markdown links in generated pages must resolve to another generated page. External links, anchors and non-Markdown targets are ignored. External link checking is disabled. |
| Documentation freshness | 10% | Percentage of generated pages whose recorded source hashes match the current analysis. Manually edited pages are not counted as stale. |
| Configuration documentation | 10% | Percentage of detected environment variable reads that are mentioned in the README or an environment example file. |

## Not-applicable metrics and weight redistribution

A metric is marked `not_applicable` when it cannot be measured, for example:

- no public symbols exist (symbol coverage, parameter/return documentation),
- no internal links exist in generated pages (link integrity),
- no generated manifest exists (freshness),
- no environment variable reads were detected (configuration documentation).

Not-applicable metrics receive effective weight 0. The remaining weights are redistributed
proportionally:

```
effective_weight_i = weight_i / sum(weights of measured metrics)
score = sum(score_i * effective_weight_i for measured metrics)
```

The result shows the base weight, effective weight, status and score of every metric, plus the
applicable weight coverage (percentage of total weight that was measured). If no metric can be
measured, the score is `not available`.

Grades: `strong` (85+), `good` (70-84.9), `fair` (50-69.9), `needs work` (below 50).

## Reproducibility

All metrics are computed deterministically from the analysis result, the generated pages and the
manifest. Generated summaries do not count as source documentation. External checks are not part of
the score.

## Recommendations

Every missing item produces a recommendation with a source location where possible: missing public
docstrings, missing parameter or return descriptions, missing essential sections, configuration
variables, broken internal links and stale pages.

## Limitations

- Docstring parsing uses common conventions. Unusual documentation styles may not be recognised.
- The score does not know whether documentation is accurate or useful.
- A repository with little public API can reach a high score with a small amount of documentation.
- Documentation health is not a security or quality audit.
