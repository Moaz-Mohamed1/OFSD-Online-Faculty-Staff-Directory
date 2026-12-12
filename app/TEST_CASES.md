# OFSD Test Cases

| ID | Module | Test case | Input / expected | Result |
|---|---|---|---|---|
| TC01 | M1 | Search finds an approved faculty member by name | Input: q=sara · Expected: only Dr. Sara Ahmed | Pass |
| TC02 | M1 | University filter narrows the results | Input: univ=Alexandria University · Expected: only Dr. Omar Hassan | Pass |
| TC03 | M1 | Search with no match returns an empty list | Input: q=zzz · Expected: [] | Pass |
| TC04 | M1 | Public profile shows approved data only | Input: pending change, then GET profile · Expected: old office B-204 | Pass |
| TC05 | M2 | Login rejects a wrong password and accepts the right one | Input: wrong, then correct password · Expected: 401 then 200 with token | Pass |
| TC06 | M2 | Session ends after 30 minutes of inactivity | Input: last activity 31 min ago · Expected: 401 | Pass |
| TC07 | M2 | Logout removes the session | Input: logout, then protected call · Expected: 401 | Pass |
| TC08 | M2 | Passwords are stored as salted hashes | Input: stored password of sara · Expected: not the plain password, has salt | Pass |
| TC09 | M3 | Faculty edit becomes a pending request visible to its university admin | Input: faculty submits office C-301 · Expected: 201, admin lists 1 request | Pass |
| TC10 | M3 | Overlapping office hours on the same day are refused | Input: Sunday 10-12 and 11-13 · Expected: 400 | Pass |
| TC11 | M3 | Approving a request publishes the new data | Input: admin approves request · Expected: profile office is C-301 | Pass |
| TC12 | M3 | Rejection requires a reason and keeps the old profile | Input: reject without reason, then with reason · Expected: 400, then 200 and office B-204 | Pass |
| TC13 | M3 | A decided request cannot be decided again | Input: approve twice · Expected: second call 409 | Pass |
| TC14 | M4 | University admin cannot decide requests of another university | Input: Alexandria admin approves Cairo request · Expected: 403 | Pass |
| TC15 | M4 | College names are unique inside one university only | Input: Cairo adds Business; Alexandria adds Business · Expected: 409, then 201 | Pass |
| TC16 | M4 | CSV import adds valid rows and reports bad ones | Input: 1 valid, 1 duplicate email, 1 unknown department · Expected: imported 1, skipped rows 3 and 4 | Pass |
| TC17 | M4 | A CSV with wrong columns is rejected and nothing is imported | Input: columns name,mail · Expected: 400, row count unchanged | Pass |
| TC18 | M4 | A faculty member cannot use university admin functions | Input: faculty adds a college · Expected: 403 | Pass |
| TC19 | M5 | System admin adds a university; duplicate name refused | Input: add Helwan twice · Expected: 201, then 409 | Pass |
| TC20 | M5 | System admin creates a University Admin limited to one university | Input: admin for Alexandria, then same email · Expected: 201 with role, then 409 | Pass |
| TC21 | M5 | Statistics show counts per university | Input: GET stats · Expected: Cairo has 2 colleges and 1 faculty member | Pass |
| TC22 | M5 | Deactivated university is hidden from public search | Input: deactivate Cairo, search sara · Expected: [] | Pass |
| TC23 | M5 | University admin cannot use system admin functions | Input: GET stats with admin token · Expected: 403 | Pass |
| TC24 | Design pattern | Singleton: one shared database connection | Input: request the instance twice · Expected: same object | Pass |
| TC25 | Design pattern | Observer: faculty is notified of a rejection with its reason | Input: admin rejects with a reason · Expected: notification contains the reason | Pass |
| TC26 | Design pattern | Observer: each request event is written to the audit log | Input: faculty submits a change · Expected: one audit row change_request_submitted | Pass |

Result: 26/26 passed. Run with: python3 test_ofsd.py
