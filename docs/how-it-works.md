# How it works

[Project overview](../README.md) · [API reference](api.md)

## Pages

| Page | Path | Access |
| --- | --- | --- |
| Login | `/login` | Public |
| Plan transfers | `/transfers-page` | Supply chain and admin |
| Import stock | `/import-stock` | Supply chain and admin |
| Edit capacities | `/edit-capacities` | Supply chain and admin; only admin can change a store's total; brand-scoped accounts see and change only their own brands, in stores that stock them |
| View planned transfers | `/public-transfers` | All roles, login required, read-only |

- Saved transfer cells are locked. To change a saved transfer, delete it and submit a replacement.
- Drag store headers or row labels to reorder the grid. The order is saved in the browser's local storage.
- The viewing page can filter incoming transfers by destination store. The filter is a display convenience, not a restriction to one manager's store. Both the page and its API require login.
- The viewing page and the management grid show transfers submitted within the last five days.
- The legacy route name `/public-transfers` refers to the view shared by all signed-in roles.
- Supply chain and admin users see management navigation; store managers see viewing and logout only.

## Available space

The API and database use `segment` for the age group: `ADULTS` or `KIDS`.

```text
Available space = configured brand/age-group capacity
                  - current FOOTWEAR stock of that brand and age group
                  - inbound planned quantities of that brand and age group submitted in the last five days
```

Slippers do not count toward capacity. Outbound plans are not subtracted from
current stock. At five days, plans stop reserving space and disappear from both
transfer lists. Their records remain in the database. Negative available space
indicates a shortfall.

## Brand capacities

Each brand has its own dedicated space, so every brand/age-group pair has its
own capacity per location. ECCO Adults and ECCO Kids are separate capacities.
The allowed pairs are listed in `BRAND_SEGMENTS` in [catalog.py](../catalog.py):

| Age group | Brands |
| --- | --- |
| `ADULTS` | BATA, CORSO, ECCO, GEOX, SCARPIERA, STUDIO |
| `KIDS` | BAMB, CORSO, ECCO, GEOX |

Other brands, such as AWLAB, ECOMM and REPLAY, have no brand capacity and are not
planned. Their FOOTWEAR stock still counts toward a store's total free space.

## Transfer eligibility

Retail sources require positive FOOTWEAR stock for the exact selected brand
and age group. Retail destinations require positive configured capacity for
that pair; zero or unset capacity hides the destination column.
Warehouses always appear as sources and destinations. A warehouse without
configured capacity has unknown available space (`null`), rather than zero.

Capacity warnings are advisory. A supply chain specialist can still submit a plan when space is low.

## Excel stock imports

Upload an `.xlsx` workbook on `/import-stock`. The importer reads the active worksheet and uses the first row as a header. The request-size limit is 5 MiB, including upload overhead.

| Workbook columns | How the importer uses them |
| --- | --- |
| A (category), F (age group) | Includes adult footwear and slippers, and kids' footwear. Rows outside those combinations are filtered out before validation and do not appear in either result count. |
| D (brand), E (location), G (quantity) | For rows within scope, a missing brand, unknown location, or missing or unconvertible quantity produces a skipped-row reason with its row number. |

Accepted rows with the same location, brand, category, and age group are summed. Each import is a full snapshot: in one transaction, all existing stock is deleted and replaced by the workbook's totals, so a store, brand, or age group missing from the workbook ends up with no stock. A workbook with no accepted rows is rejected with 400 and leaves stock unchanged.

## Design decisions

- **Advisory capacity:** supply chain specialists keep the final decision
  about a plan. The tool provides capacity guidance; actual transfers happen in CRM.
- **Per-brand capacity:** each brand has dedicated store space, so stock of
  one brand/age-group pair never uses another pair's capacity.
- **Partial-success submissions:** valid rows can be saved while rejected rows
  are returned for correction. Clients must inspect both `created` and `errors`.
- **Working plans, not history:** CRM is the system of record for transaction
  history. Deleting a plan removes it permanently without an audit trail. There
  is no update endpoint: changing a saved transfer means deleting it and
  submitting a replacement.

## Current limitations

- If `/stores` or `/transfers` returns a successful response containing a JSON
  value other than an array, the planner treats it as an empty list.
- Unsaved drafts are separate for each brand and age group. Reloading the
  planner discards them.
- The planner filters eligible sources and destinations by stock and configured
  capacity. The transfer submission API validates the submitted rows without
  applying those grid filters.
- Transfer timestamps use server-local time (Asia/Tbilisi in Docker). The API
  sends them without a timezone offset.
- The transfer grid uses React and ReactDOM. Babel compiles its JSX in the browser. All three scripts are version-pinned on unpkg and have integrity hashes. Loading the grid depends on the CDN. [Planner template](../templates/transfers.html)
- The UI mixes Georgian and English, including the `Adults` and `Kids` labels.
- Deleting a plan permanently removes it from the app without an audit record.
