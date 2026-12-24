"""Daily event counts from the public GA4 e-commerce sample in BigQuery.

Dataset: bigquery-public-data.ga4_obfuscated_sample_ecommerce (2020-11-01 to 2021-01-31).
Only aggregated daily counts are stored locally; raw event rows are never saved.
Run with your own billing project:  python -m gates.data_ga4 --project YOUR_PROJECT [--dry-run]
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path

OUT = Path(os.environ.get("GATES_DATA_DIR", Path(__file__).resolve().parents[2] / "data")) / "interim" / "ga4_daily_counts.csv"

QUERY = """
SELECT
  PARSE_DATE('%Y%m%d', event_date) AS date,
  event_name,
  IFNULL(device.category, '(none)') AS device_category,
  IFNULL(geo.country, '(none)')     AS country,
  COUNT(*)                          AS events
FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
  AND event_name IN ('session_start', 'page_view', 'view_item', 'add_to_cart',
                     'begin_checkout', 'add_payment_info', 'purchase')
GROUP BY 1, 2, 3, 4
ORDER BY 1, 2, 3, 4
"""


def main() -> None:
    from google.cloud import bigquery

    p = argparse.ArgumentParser()
    p.add_argument("--project", required=True, help="your own GCP billing project")
    p.add_argument("--dry-run", action="store_true", help="only report bytes that would be scanned")
    a = p.parse_args()
    client = bigquery.Client(project=a.project)
    cfg = bigquery.QueryJobConfig(dry_run=a.dry_run, use_query_cache=False)
    job = client.query(QUERY, job_config=cfg)
    if a.dry_run:
        print(f"bytes that would be processed: {job.total_bytes_processed:,}")
        return
    df = job.to_dataframe()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT, index=False)
    print(f"wrote {len(df):,} rows to {OUT}")


if __name__ == "__main__":
    main()
