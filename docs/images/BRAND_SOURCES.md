# Brand assets in the architecture diagram

The LinkedIn PNG and GitHub SVG contain vector marks for the technologies shown in the project. `brand_icons.json` stores the source SVG data so `scripts/build_architecture_diagram.py` can regenerate one self-contained illustration without network access.

| Mark | Source | Use in this project |
| --- | --- | --- |
| Python | [Simple Icons Python](https://github.com/simple-icons/simple-icons/blob/develop/icons/python.svg) | Public-source acquisition and deterministic CDC generator |
| Apache Parquet | [Simple Icons Apache Parquet](https://github.com/simple-icons/simple-icons/blob/develop/icons/apacheparquet.svg) | Public raw source files |
| Databricks | [Simple Icons Databricks](https://github.com/simple-icons/simple-icons/blob/develop/icons/databricks.svg) | Observed C02 Bronze environment |
| Apache Spark | [Simple Icons Apache Spark](https://github.com/simple-icons/simple-icons/blob/develop/icons/apachespark.svg) | Prepared Silver and CDC Spark transformations |
| Delta Lake | [Databricks Delta Lake icon](https://www.databricks.com/sites/default/files/2023-03/icon-orange_delta-lake.svg) | Delta table design and Gold products |
| pandas | [Simple Icons pandas](https://github.com/simple-icons/simple-icons/blob/develop/icons/pandas.svg) | Local reliability audit |
| Plotly | [Simple Icons Plotly](https://github.com/simple-icons/simple-icons/blob/develop/icons/plotly.svg) | Offline Control Tower |
| GitHub and GitHub Actions | [Simple Icons GitHub](https://github.com/simple-icons/simple-icons/blob/develop/icons/github.svg), [GitHub Actions](https://github.com/simple-icons/simple-icons/blob/develop/icons/githubactions.svg) | Portfolio destination and workflow definition |

The SQL Shed stage uses a **custom generic bank glyph** with the SQL Shed name, not an official SQL Shed logo. The dataset is attributed in the [README](../../README.md) and [C01 report](../checkpoints/C01.md).

Simple Icons publishes a [license and trademark disclaimer](https://github.com/simple-icons/simple-icons/blob/develop/DISCLAIMER.md). Brand names and marks remain associated with their respective owners. Their appearance here identifies technologies used or prepared in this educational portfolio; it does not imply vendor endorsement. The diagram was prepared on 2026-11-29.
