# API reference

[Project overview](../README.md) · [How it works](how-it-works.md)

## Authentication

For an API client, first request `GET /login`, keep the session cookie, and read
the token from the page's `<meta name="csrf-token">` element. Send the token in
`X-CSRFToken` on every POST, PUT, and DELETE, including login, logout, and Excel
uploads. Keep the session cookie updated from responses. The web pages handle
this automatically. Send credentials and other JSON payloads as JSON and
upload workbooks as multipart form data.

Login is limited to ten requests per minute per client IP and returns HTTP 429
when the limit is exceeded. A successful login returns a role-specific
`next_page`. Sessions expire after one hour of inactivity. All roles can read
`/view-transfers`. Management endpoints require `supply_chain` or `admin` and
return HTTP 403 for a signed-in store manager. Setting a store's total capacity
requires `admin` and returns HTTP 403 for every other role. A `supply_chain`
account with a brand scope can change only its own capacity group and plan
only the transfer groups inside it (BATA and BAMBINO both cover BATABAMBINO);
other groups return HTTP 403.

## Endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/ready` | Public readiness check. Returns 200 when the app can read `users` and reach rate-limit storage, or 503 if either check fails. |
| POST | `/login` | Sign in with `username` and `password` |
| POST | `/logout` | End the login session |
| GET | `/stores` | List stores and warehouses |
| GET | `/transfer-options?brand_group=ECCO%20ADULTS` | Get eligible locations; each destination has `free_space`, `capacity`, `total_free_space` and `total_capacity` |
| GET | `/transfers` | List planned transfers from the last three days |
| POST | `/transfers` | Submit a batch of planned transfers |
| DELETE | `/transfers/<id>` | Permanently delete a planned transfer |
| GET | `/view-transfers` | View transfers from the last three days with source and destination names |
| GET | `/capacities` | List capacity group capacities by location |
| PUT | `/capacities/<store_id>/<brand_group>` | Set a capacity group's capacity with `{"capacity": 125}`, e.g. `/capacities/3/BATABAMBINO` |
| PUT | `/stores/<store_id>/total-capacity` | Admin only: set a store's total footwear capacity with `{"capacity": 9500}` |
| POST | `/import-stock` | Upload an `.xlsx` file in form field `file`; replaces all stored stock (400 and no change if no row is accepted) |
| GET | `/current-stock` | List stored stock quantities |
| GET | `/last-stock-update` | Get the newest stock timestamp |

## Submitting transfers

Transfer submission expects `{"transfers": [...]}`. Each row needs `brand_group`
(a transfer group), `quantity`, `from_store_id`, and `to_store_id`. For a list of rows,
the response contains `created` and `errors`. HTTP 201 means full success,
207 means partial success, and 400 means no rows were accepted. An invalid
batch structure returns HTTP 400 with a single `error` field. Row-error indexes start
at zero. Transfers require a valid catalog pair, a whole-number quantity from
1 through 2,147,483,647, and two different existing stores with integer IDs.
Capacity values must be integers from 0 through 2,147,483,647.
