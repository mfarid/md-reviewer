# Product catalogue import

## [S01] Summary
Let merchants upload a CSV file, check each product and publish the catalogue in one batch. Keep the current catalogue live until the new one is ready.

## [S02] Decision needed
What should happen when a product already exists?

- Update the product using its SKU.
- Skip it and include the reason in a report.

## [S03] Failure handling
Keep valid rows as drafts. Provide a downloadable error report for rejected rows.

### Example
| Row | Issue |
| --- | --- |
| 12 | Missing price |
| 48 | Unknown category |

## [S04] Publication
Let the merchant preview and publish the valid rows after reviewing the error report.
