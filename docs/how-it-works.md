# How it works

[Project overview](../README.md) · [API reference](api.md)

## Pages

| Page | Path | Access |
| --- | --- | --- |
| Login | `/login` | Public |
| Plan transfers | `/transfers-page` | Supply chain and admin |
| Import stock | `/import-stock` | Supply chain and admin |
| Edit capacities | `/edit-capacities` | Supply chain and admin; only admin can change a store's total; brand-scoped accounts see and change only their own capacity group, in stores that stock it |
| View planned transfers | `/public-transfers` | All roles, login required, read-only |

- Saved transfers stay editable in the grid. For example, changing `10` to `10+5` adds a second transfer of 5; removing a number deletes that transfer.
- Drag store headers or row labels to reorder the grid. The order is saved in the browser's local storage.
- The viewing page can filter incoming transfers by destination store. The filter is a display convenience, not a restriction to one manager's store. Both the page and its API require login.
- The viewing page and the management grid show transfers submitted within the last three days.
- The legacy route name `/public-transfers` refers to the view shared by all signed-in roles.
- Supply chain and admin users see management navigation; store managers see viewing and logout only.

## Available space

```text
Available space = capacity of the capacity group
                  - current FOOTWEAR stock of every brand and age group in that capacity group
                  - inbound planned quantities of every transfer group in it submitted in the last three days
```

Slippers do not count toward capacity. Outbound plans are not subtracted from
current stock. After three days, plans stop reserving space and disappear from both
transfer lists. Their records remain in the database. Negative available space
indicates a shortfall.

## Brand groups

Brands that arrive together from the warehouse share one space. Each location
has one capacity per capacity group, and transfers are planned per transfer
group. Both lists are in [catalog.py](../catalog.py):

| Capacity group | Transfer groups | Brands and age groups |
| --- | --- | --- |
| BATABAMBINO | BATABAMBINO | BATA Adults, BAMB Kids |
| | ECCO KIDS | ECCO Kids |
| | GEOX KIDS | GEOX Kids |
| CORSO | CORSO | CORSO Adults, CORSO Kids |
| ECCO ADULTS | ECCO ADULTS | ECCO Adults |
| GEOX ADULTS | GEOX ADULTS | GEOX Adults |
| SCARPIERA | SCARPIERA | SCARPIERA Adults |
| STUDIO | STUDIO | STUDIO Adults |

A transfer of ECCO KIDS into a store uses the same BATABAMBINO space as a
transfer of BATABAMBINO. Stock imports keep brand and age group; the app adds
them up per group.

CORSO is listed in `TOTAL_ONLY_GROUPS`. A store whose only capacity group is
CORSO, with no footwear stock of other brands, shows a single "ჯამური" row:
its CORSO capacity and its total are one number. Saving either one (CORSO
capacity by a CORSO or admin account, total by admin) sets both, and the
planner shows only the ჯამური free space for CORSO.

Other brands, such as AWLAB, ECOMM and REPLAY, have no brand capacity and are not
planned. Their FOOTWEAR stock still counts toward a store's total free space.

## Transfer eligibility

Retail sources require positive FOOTWEAR stock in the selected transfer
group. Retail destinations require positive configured capacity for its
capacity group; zero or unset capacity hides the destination column.
Warehouses always appear as sources and destinations. A warehouse without
configured capacity has unknown available space (`null`), rather than zero.

Capacity warnings are advisory. A supply chain specialist can still submit a plan when space is low.

The total is the main limit. Free brand space does not mean a store can take
more footwear. In the planner, ჯამური is the bold badge, and ბრენდი sits
under it as a guide. Both badges subtract the quantities typed but not yet
saved in the selected group, and both turn amber below 10% of their capacity
and red below zero. If saving would leave a receiving store's ჯამური below
zero, the planner lists those stores and asks for confirmation before saving.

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
- **Brand group capacity:** brands delivered together share one space, so a
  mixed warehouse replenishment fits one capacity. Stock of one capacity group
  never uses another group's capacity.
- **Partial-success submissions:** valid rows can be saved while rejected rows
  are returned for correction. Clients must inspect both `created` and `errors`.
- **Working plans, not history:** CRM is the system of record for transaction
  history. Deleting a plan removes it permanently without an audit trail. There
  is no update endpoint: changing a saved transfer means deleting it and
  submitting a replacement.

## Current limitations

- If `/stores` or `/transfers` returns a successful response containing a JSON
  value other than an array, the planner treats it as an empty list.
- Unsaved drafts are separate for each transfer group. Reloading the
  planner discards them.
- The planner filters eligible sources and destinations by stock and configured
  capacity. The transfer submission API validates the submitted rows without
  applying those grid filters.
- Transfer timestamps use server-local time (Asia/Tbilisi in Docker). The API
  sends them without a timezone offset.
- The transfer grid uses React and ReactDOM. Babel compiles its JSX in the browser. All three scripts are version-pinned on unpkg and have integrity hashes. Loading the grid depends on the CDN. [Planner template](../templates/transfers.html)
- The UI mixes Georgian and English.
- Deleting a plan permanently removes it from the app without an audit record.
