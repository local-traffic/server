# Pairing

```
website (owner signed in)                  device config page                       server
  "Add device", optional name ──────────────────────────────────────────────────► creates pairing code
  shows link <server>/pair/K7M4-Q2XP ◄─────────────────────────────────────────── (single use, 15 min)
                 │ owner copies it
                 └────────────────► pastes link, "Pair"
                                    generates Ed25519 key pair
                                    POST /api/report/v1/pair (signed, new key) ─► checks code, creates device
                                    stores device_id, server URL ◄─────────────── {device_id, ...}
                                    sends zones + snapshot ──────────────────────►
  device page shows "paired" + snapshot ◄─────────────────────────────────────────
```

## Pairing code
- **PAIR-CODE-1** A code is 8 characters from the 31-character alphabet `ABCDEFGHJKMNPQRSTUVWXYZ23456789` (no
  0/O, 1/I/L), drawn with a cryptographically secure generator (≈ 39.6 bits). Shown as `K7M4-Q2XP`.
- **PAIR-CODE-2** Input is normalized before lookup: dashes and spaces removed, upper-cased. So `k7m4 q2xp`,
  `K7M4-Q2XP` and `K7M4Q2XP` are the same code.
- **PAIR-CODE-3** A code belongs to the owner who created it, is valid for 15 minutes, and can be used once.
- **PAIR-CODE-4** Only a hash of the code is stored (sha256 of the normalized code).
- **PAIR-CODE-5** A code may name an existing device of the same owner (*replace key*, see below); otherwise it
  carries an optional device name (default "Device <n>", n = owner's device count + 1).
- The website shows the code as a link `<server>/pair/K7M4-Q2XP` (the link tells the device which server to use)
  and as the bare code. A device given only a bare code uses the default server URL.

## `POST /api/report/v1/pair`
The device generates a fresh Ed25519 key pair for every pairing; the private key never leaves the device.
```json
{
  "format": "report/1.0",
  "pairing_code": "K7M4Q2XP",
  "public_key": "<standard base64 of the 32-byte raw Ed25519 public key>",
  "sent_at": "2026-11-05T14:35:07.412Z",
  "software": {"version": "0.1.0", "commit": "84f79ce"},
  "clock": {"is_ntp_synced": true}
}
```
Headers: `X-Signature` only (no `X-Device-Id`).
- **PAIR-REQ-1** The signature (over the raw body, as RPT-SIG-1) is verified with `public_key` from the body;
  failure → `401 bad_signature`. This proves the device holds the private key.
- **PAIR-REQ-2** `public_key` that is not 32 bytes after base64 decoding → `400 invalid_field`.
- **PAIR-REQ-3** Unknown code → `404 unknown_code`; expired → `410 code_expired`; already used → `410 code_used`.
- **PAIR-REQ-4** A public key already used by any device, active or revoked → `400 invalid_field` (keys are
  never reused).
- **PAIR-REQ-5** On success, in one transaction: create the device (owner and name from the code, the public key,
  status `active`, private, badge *new*, `paired_at` now), mark the code used, store the request in the request
  log. Device id: `dev_` + 16 lowercase hex characters from a secure generator.
- **PAIR-REQ-6** `200` body:
  ```json
  {"device_id": "dev_3f9a0c7e12b45d68", "device_name": "Kodaňská window", "owner_name": "Jana N.",
   "server_time": "2026-11-05T14:35:07.530Z"}
  ```
  `owner_name`: the account's display name (first name + initial of the last name when known, else the
  username).
- **PAIR-RATE-1** At most 10 `pair` requests per client IP per 10 minutes; more → `429 too_many_attempts`.
  Counted before any other check, including failed ones.

## Removing and moving a device
| action | where | rule |
|---|---|---|
| **Delete device** | website, owner | **PAIR-DEL-1** device and all its data deleted (REQ-DATA-2); its id and public key go to `RevokedDeviceKey` so the device gets `403 device_revoked` |
| **Unpair** | device page, signed `POST /api/report/v1/unpair` with only the envelope | **PAIR-UNP-1** key revoked, status `unpaired_by_device`, data kept; the owner sees it and decides whether to delete. `200 {"device_status": "unpaired_by_device", "server_time": "..."}`. Repeating the request → `403 device_revoked` |
| **Block** | Django admin, operator | **PAIR-BLK-1** status `blocked`, key revoked, hidden from all public endpoints, data kept for inspection |
| **Replace key** | website, owner | **PAIR-RPL-1** a pairing code naming an existing device; pairing with it puts the new public key on the same `device_id`, revokes the old key (`RevokedDeviceKey`), status back to `active`; history and badge stay, every counting point of the device gets `needs_check` |
| **Move to another owner** | – | unpair on the device, pair with the new owner's code: a new device; the old owner keeps or deletes the old history |

- **PAIR-UNP-2** Unpairing from the device never deletes server data: someone with access to the device's page
  must not be able to erase the owner's history.
- **PAIR-RPL-2** Replace key works for any status except `blocked` (a blocked device stays blocked until the
  operator lifts it).
