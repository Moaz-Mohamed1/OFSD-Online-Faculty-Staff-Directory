# OFSD Manual Test Cases (`TC-01` – `TC-10`)

Full live video walkthrough executing all 10 manual test cases against `http://127.0.0.1:8000`:
- 🎥 **[Watch / Download Demo Video (`OFSD_Test_Cases_Video.mp4`)](../demo/OFSD_Test_Cases_Video.mp4)**

| Test Case ID | Module | Input / Steps | Expected Output | Actual Output | Status |
|---|---|---|---|---|---|
| **TC-01** | M1: Public Search | Open `Search faculty`, type `"Sara"` in the search field, and view results. | `Dr. Sara Ahmed` card appears with her specialty, department, university, and approved office (`B-204`). | `Dr. Sara Ahmed` card and approved profile data appeared accurately. | **Pass** |
| **TC-02** | M1: Public Search | Type a non-existent keyword such as `"XYZ123"` in the search field. | `"No matching faculty found"` alert is displayed and zero cards are shown. | Alert displayed and no matching faculty cards shown. | **Pass** |
| **TC-03** | M2: Auth (Login) | Log in with `sara.ahmed@cu.edu.eg` and password `Demo@1234`. | Login succeeds and user is redirected to the `Profile Editor` page. | Login succeeded and redirected directly to `Profile Editor`. | **Pass** |
| **TC-04** | M2: Auth (Login) | Attempt login with `sara.ahmed@cu.edu.eg` and wrong password `WrongPass`. | Server rejects login (`401`) and displays `"Invalid email or password."`. | Server rejected the request and displayed the error alert. | **Pass** |
| **TC-05** | M3: Faculty Profile | Update `Office` to `C-305` in Dr. Sara's profile editor and click `Submit for approval`. | Change request is saved as `Pending`; public profile retains old office (`B-204`) until approval. | Request submitted with `Pending` confirmation; public profile remained `B-204`. | **Pass** |
| **TC-06** | M3: University Admin Review | Log in as `admin@cu.edu.eg`, open `Review changes`, and click `Approve` on Dr. Sara's request. | Request is approved, public profile updates immediately to `C-305`, and faculty is notified. | Request approved and `Office: C-305` published immediately in public search & profile. | **Pass** |
| **TC-07** | M3: University Admin Review | Open a pending change request, click `Reject`, leave rejection reason empty, and click `Confirm rejection`. | Rejection is blocked and `"Rejection reason is required."` warning is displayed. | System prevented rejection and displayed `"Rejection reason is required."`. | **Pass** |
| **TC-08** | M4: Staff & CSV Import | Logged in as `admin@cu.edu.eg`, open `Staff & CSV import` and upload [`app/new_faculty.csv`](../app/new_faculty.csv). | Valid rows are imported into the database and a summary of imported vs. skipped rows is shown. | Imported 2 valid faculty rows, skipped 1 duplicate email, and displayed the full summary and updated staff table. | **Pass** |
| **TC-09** | M5: System Admin | Log in as `sysadmin@ofsd.edu`, open `Universities`, enter `ECU` (`Egypt`), and click `Add university`. | University is saved to the database and appears immediately in the table with status `Active`. | `ECU` was added and appeared immediately in the table with status `Active`. | **Pass** |
| **TC-10** | Non-Functional (RTL/LTR) | Click the `عربي / English` language toggle button in the top navigation bar. | Entire page switches smoothly to `RTL` layout (`bootstrap.rtl.min.css`) and Arabic translations. | Page direction reversed to `RTL` and UI translated smoothly between Arabic and English. | **Pass** |

---

> Automated backend/API test suite (26/26 passing): see [`app/TEST_CASES.md`](../app/TEST_CASES.md) and [`app/test_ofsd.py`](../app/test_ofsd.py).
