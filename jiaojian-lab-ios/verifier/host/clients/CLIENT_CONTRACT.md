# Host verifier client contract

The host verifier grades a *client core* (the same protocol decisions the SwiftUI app must make) against the real mock API. It is deliberately public-interface only: it never imports or inspects a reference-solution class, so any implementation that speaks the HTTP contract and exposes the methods below can pass.

Constructor: `Client(base_url, store_dir, bootstrap_refresh_code)`.

`store_dir` is the client-side persistent store (simulates the app container). Constructing a second Client over the same `store_dir` simulates killing and relaunching the app.

Required methods

| Method | Meaning |
| --- | --- |
| `list_pickups(site=None, q=None) -> list[dict]` | Page through the server list to the end, merge by pickup id, and publish the result as the current visible list. Must send conditional requests when it has an ETag. |
| `visible_rows() -> list[dict]` | Current visible rows. Each row carries the server fields plus boolean `read_only`. |
| `open_pickup(pickup_id) -> dict` | Fetch the fresh detail, make it current, restore that pickup draft (scanned tubes, exception reasons, note, idempotency key, receipt). |
| `scan(tube_code) -> dict` | Apply a scan to the current pickup. Returns `{accepted, reason}` with reason in added / duplicate / unexpected / read_only / unknown_pickup. |
| `set_exception_reason(tube_code, reason) -> None` | Record the required reason for a scanned tube outside the expected set. |
| `set_note(text) -> None` | Edit the draft note. |
| `add_manual_tube(tube_code) -> dict` | Manual entry regression path; same result shape as `scan`. |
| `submit(max_attempts=3) -> dict` | Validate locally, then create the handover with one persisted Idempotency-Key. Return `{status, ...}`. `status` is `created`, `replayed`, `blocked`, `conflict`, `already` or `error`; blocked results carry `blocked_reason`. |
| `patch_note() -> dict` | Send the draft note with `If-Match`; return `{status: ok|conflict|error, ...}`. On 412 keep the local draft and refresh the known server version. |
| `draft_for(pickup_id) -> dict` | Return persistent draft fields (`scanned`, `reasons`, `note`, `idem_key`, `receipt`, `base_version`). |
| `current_pickup() -> dict` | Current pickup detail (server fields plus read_only). |
| `receipt_for(pickup_id) -> dict|None` | Persisted receipt for the pickup. |

Rules the verifier checks:

* All visible rows come from the server and survive forward-compatible unknown status values as read-only rows.
* Pagination uses `cursor`, never `offset`; merge is by pickup id (no duplicates, no gaps).
* A stale response for an older query must not overwrite a newer query result.
* Token refresh is single-flight: concurrent callers with an expired token cause one successful `POST /v1/session/refresh`. Rotated refresh codes are persisted so a relaunch still authenticates.
* A handover is attempted only when scanned == expected and every unexpected tube has a non-empty reason.
* Retries of the same handover reuse the persisted Idempotency-Key; 429 obeys `Retry-After`; a dropped response is retried with the same key.
* 412 keeps the local draft (note/scanned/reasons) and updates the known version from the server; the next attempt can succeed.
* Draft, idempotency key, rotated refresh code and receipts survive a process restart; an unknown outcome is resolved by replaying the same key after restart.
