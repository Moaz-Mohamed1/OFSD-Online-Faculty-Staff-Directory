"""OFSD tests: run `python3 test_ofsd.py`. Writes TEST_CASES.md with the result of every case."""
import os, unittest
from urllib.parse import urlparse
from server import make_app, PW, SESSION_SECONDS, Database

class OFSDTests(unittest.TestCase):
    def setUp(self):
        self.app = make_app()

    def call(self, method, path, body=None, token=None):
        return self.app.handle(method, urlparse(path), body or {}, token)

    def login(self, email, pw=PW):
        status, data = self.call('POST', '/api/login', {'email': email, 'password': pw})
        self.assertEqual(status, 200)
        return data['token']

    def submit(self, token, **extra):
        body = {'title': 'Associate Professor', 'office': 'C-301'}
        body.update(extra)
        return self.call('POST', '/api/profile', body, token)

    def test_tc01_search_approved(self):
        """M1 | Search finds an approved faculty member by name | Input: q=sara | Expected: only Dr. Sara Ahmed"""
        status, rows = self.call('GET', '/api/search?q=sara')
        self.assertEqual(status, 200)
        self.assertEqual([r['full_name'] for r in rows], ['Dr. Sara Ahmed'])

    def test_tc02_search_filter_university(self):
        """M1 | University filter narrows the results | Input: univ=Alexandria University | Expected: only Dr. Omar Hassan"""
        status, rows = self.call('GET', '/api/search?univ=Alexandria University')
        self.assertEqual([r['full_name'] for r in rows], ['Dr. Omar Hassan'])

    def test_tc03_search_no_match(self):
        """M1 | Search with no match returns an empty list | Input: q=zzz | Expected: []"""
        self.assertEqual(self.call('GET', '/api/search?q=zzz'), (200, []))

    def test_tc04_pending_change_not_public(self):
        """M1 | Public profile shows approved data only | Input: pending change, then GET profile | Expected: old office B-204"""
        self.submit(self.login('sara.ahmed@cu.edu.eg'))
        status, prof = self.call('GET', '/api/faculty/1')
        self.assertEqual((status, prof['office']), (200, 'B-204'))

    def test_tc05_login_wrong_and_right_password(self):
        """M2 | Login rejects a wrong password and accepts the right one | Input: wrong, then correct password | Expected: 401 then 200 with token"""
        self.assertEqual(self.call('POST', '/api/login', {'email': 'sara.ahmed@cu.edu.eg', 'password': 'bad'})[0], 401)
        status, data = self.call('POST', '/api/login', {'email': 'sara.ahmed@cu.edu.eg', 'password': PW})
        self.assertEqual(status, 200)
        self.assertIn('token', data)

    def test_tc06_session_expires(self):
        """M2 | Session ends after 30 minutes of inactivity | Input: last activity 31 min ago | Expected: 401"""
        token = self.login('sara.ahmed@cu.edu.eg')
        self.app.sessions[token]['last'] -= SESSION_SECONDS + 60
        self.assertEqual(self.call('GET', '/api/notifications', None, token)[0], 401)

    def test_tc07_logout_ends_session(self):
        """M2 | Logout removes the session | Input: logout, then protected call | Expected: 401"""
        token = self.login('sara.ahmed@cu.edu.eg')
        self.assertEqual(self.call('POST', '/api/logout', None, token)[0], 200)
        self.assertEqual(self.call('GET', '/api/notifications', None, token)[0], 401)

    def test_tc08_password_is_hashed(self):
        """M2 | Passwords are stored as salted hashes | Input: stored password of sara | Expected: not the plain password, has salt"""
        stored = self.app.q1('SELECT password_hash FROM AppUser WHERE email = ?', ('sara.ahmed@cu.edu.eg',))['password_hash']
        self.assertNotEqual(stored, PW)
        self.assertIn('$', stored)

    def test_tc09_change_request_pending_and_notifies_admin(self):
        """M3 | Faculty edit becomes a pending request visible to its university admin | Input: faculty submits office C-301 | Expected: 201, admin lists 1 request"""
        status, data = self.submit(self.login('sara.ahmed@cu.edu.eg'))
        self.assertEqual((status, data['status']), (201, 'pending'))
        status, reqs = self.call('GET', '/api/requests', None, self.login('admin@cu.edu.eg'))
        self.assertEqual([r['request_id'] for r in reqs], [data['request_id']])

    def test_tc10_overlapping_office_hours_rejected(self):
        """M3 | Overlapping office hours on the same day are refused | Input: Sunday 10-12 and 11-13 | Expected: 400"""
        hours = [{'day': 'Sunday', 'start': '10:00', 'end': '12:00'}, {'day': 'Sunday', 'start': '11:00', 'end': '13:00'}]
        status, _ = self.submit(self.login('sara.ahmed@cu.edu.eg'), office_hours=hours)
        self.assertEqual(status, 400)

    def test_tc11_approve_publishes_change(self):
        """M3 | Approving a request publishes the new data | Input: admin approves request | Expected: profile office is C-301"""
        rid = self.submit(self.login('sara.ahmed@cu.edu.eg'))[1]['request_id']
        status, _ = self.call('POST', f'/api/requests/{rid}/decision', {'decision': 'approve'}, self.login('admin@cu.edu.eg'))
        self.assertEqual(status, 200)
        self.assertEqual(self.call('GET', '/api/faculty/1')[1]['office'], 'C-301')

    def test_tc12_reject_needs_reason_and_keeps_old_data(self):
        """M3 | Rejection requires a reason and keeps the old profile | Input: reject without reason, then with reason | Expected: 400, then 200 and office B-204"""
        rid = self.submit(self.login('sara.ahmed@cu.edu.eg'), office='D-999')[1]['request_id']
        adm = self.login('admin@cu.edu.eg')
        self.assertEqual(self.call('POST', f'/api/requests/{rid}/decision', {'decision': 'reject'}, adm)[0], 400)
        status, data = self.call('POST', f'/api/requests/{rid}/decision', {'decision': 'reject', 'reason': 'Office not verified'}, adm)
        self.assertEqual((status, data['status']), (200, 'rejected'))
        self.assertEqual(self.call('GET', '/api/faculty/1')[1]['office'], 'B-204')

    def test_tc13_decided_request_cannot_change(self):
        """M3 | A decided request cannot be decided again | Input: approve twice | Expected: second call 409"""
        rid = self.submit(self.login('sara.ahmed@cu.edu.eg'))[1]['request_id']
        adm = self.login('admin@cu.edu.eg')
        self.call('POST', f'/api/requests/{rid}/decision', {'decision': 'approve'}, adm)
        self.assertEqual(self.call('POST', f'/api/requests/{rid}/decision', {'decision': 'approve'}, adm)[0], 409)

    def test_tc14_admin_cannot_review_other_university(self):
        """M4 | University admin cannot decide requests of another university | Input: Alexandria admin approves Cairo request | Expected: 403"""
        rid = self.submit(self.login('sara.ahmed@cu.edu.eg'))[1]['request_id']
        status, _ = self.call('POST', f'/api/requests/{rid}/decision', {'decision': 'approve'}, self.login('admin@alex.edu.eg'))
        self.assertEqual(status, 403)

    def test_tc15_college_name_unique_per_university(self):
        """M4 | College names are unique inside one university only | Input: Cairo adds Business; Alexandria adds Business | Expected: 409, then 201"""
        cu, alex = self.login('admin@cu.edu.eg'), self.login('admin@alex.edu.eg')
        self.assertEqual(self.call('POST', '/api/colleges', {'name': 'Business'}, cu)[0], 409)
        self.assertEqual(self.call('POST', '/api/colleges', {'name': 'Business'}, alex)[0], 201)

    def test_tc16_csv_import_skips_bad_rows(self):
        """M4 | CSV import adds valid rows and reports bad ones | Input: 1 valid, 1 duplicate email, 1 unknown department | Expected: imported 1, skipped rows 3 and 4"""
        csv_text = ('full_name,email,college,department,title\n'
                    'Dr. New Person,new.person@cu.edu.eg,Engineering,Computer Science,Lecturer\n'
                    'Dr. Copy,sara.ahmed@cu.edu.eg,Engineering,Computer Science,Lecturer\n'
                    'Dr. Wrong,wrong.dept@cu.edu.eg,Engineering,Nonexistent,Lecturer\n')
        status, res = self.call('POST', '/api/import', {'csv': csv_text}, self.login('admin@cu.edu.eg'))
        self.assertEqual((status, res['imported']), (200, 1))
        self.assertEqual([s['row'] for s in res['skipped']], [3, 4])

    def test_tc17_csv_wrong_columns_imports_nothing(self):
        """M4 | A CSV with wrong columns is rejected and nothing is imported | Input: columns name,mail | Expected: 400, row count unchanged"""
        before = self.app.q1('SELECT COUNT(*) AS n FROM FacultyMember')['n']
        status, _ = self.call('POST', '/api/import', {'csv': 'name,mail\nx,y\n'}, self.login('admin@cu.edu.eg'))
        self.assertEqual(status, 400)
        self.assertEqual(self.app.q1('SELECT COUNT(*) AS n FROM FacultyMember')['n'], before)

    def test_tc18_faculty_cannot_use_admin_api(self):
        """M4 | A faculty member cannot use university admin functions | Input: faculty adds a college | Expected: 403"""
        self.assertEqual(self.call('POST', '/api/colleges', {'name': 'X'}, self.login('sara.ahmed@cu.edu.eg'))[0], 403)

    def test_tc19_add_university_and_duplicate(self):
        """M5 | System admin adds a university; duplicate name refused | Input: add Helwan twice | Expected: 201, then 409"""
        sysadm = self.login('sysadmin@ofsd.edu')
        body = {'name': 'Helwan University', 'country': 'Egypt'}
        self.assertEqual(self.call('POST', '/api/universities', body, sysadm)[0], 201)
        self.assertEqual(self.call('POST', '/api/universities', body, sysadm)[0], 409)

    def test_tc20_create_university_admin(self):
        """M5 | System admin creates a University Admin limited to one university | Input: admin for Alexandria, then same email | Expected: 201 with role, then 409"""
        sysadm = self.login('sysadmin@ofsd.edu')
        body = {'email': 'new.admin@alex.edu.eg', 'university_id': 2}
        self.assertEqual(self.call('POST', '/api/admins', body, sysadm)[0], 201)
        row = self.app.q1('SELECT role, university_id FROM AppUser WHERE email = ?', ('new.admin@alex.edu.eg',))
        self.assertEqual((row['role'], row['university_id']), ('university_admin', 2))
        self.assertEqual(self.call('POST', '/api/admins', body, sysadm)[0], 409)

    def test_tc21_statistics_per_university(self):
        """M5 | Statistics show counts per university | Input: GET stats | Expected: Cairo has 2 colleges and 1 faculty member"""
        status, rows = self.call('GET', '/api/stats', None, self.login('sysadmin@ofsd.edu'))
        cairo = next(r for r in rows if r['name'] == 'Cairo University')
        self.assertEqual((status, cairo['colleges'], cairo['faculty']), (200, 2, 1))

    def test_tc22_inactive_university_hidden(self):
        """M5 | Deactivated university is hidden from public search | Input: deactivate Cairo, search sara | Expected: []"""
        self.call('POST', '/api/universities/1/status', {'status': 'inactive'}, self.login('sysadmin@ofsd.edu'))
        self.assertEqual(self.call('GET', '/api/search?q=sara'), (200, []))

    def test_tc23_university_admin_cannot_use_system_api(self):
        """M5 | University admin cannot use system admin functions | Input: GET stats with admin token | Expected: 403"""
        self.assertEqual(self.call('GET', '/api/stats', None, self.login('admin@cu.edu.eg'))[0], 403)

    def test_tc24_singleton_one_connection(self):
        """Design pattern | Singleton: one shared database connection | Input: request the instance twice | Expected: same object"""
        self.assertIs(Database.instance(), Database.instance())

    def test_tc25_observer_notifies_faculty(self):
        """Design pattern | Observer: faculty is notified of a rejection with its reason | Input: admin rejects with a reason | Expected: notification contains the reason"""
        rid = self.submit(self.login('sara.ahmed@cu.edu.eg'))[1]['request_id']
        self.call('POST', f'/api/requests/{rid}/decision', {'decision': 'reject', 'reason': 'Office not verified'}, self.login('admin@cu.edu.eg'))
        status, notes = self.call('GET', '/api/notifications', None, self.login('sara.ahmed@cu.edu.eg'))
        self.assertTrue(any('rejected' in n['message'] and 'Office not verified' in n['message'] for n in notes))

    def test_tc26_observer_writes_audit_log(self):
        """Design pattern | Observer: each request event is written to the audit log | Input: faculty submits a change | Expected: one audit row change_request_submitted"""
        self.submit(self.login('sara.ahmed@cu.edu.eg'))
        self.assertEqual(self.app.q1("SELECT COUNT(*) AS n FROM AuditLog WHERE action = 'change_request_submitted'")['n'], 1)

def write_report(result):
    failed = {t.id().rsplit('.', 1)[-1] for t, _ in result.failures + result.errors}
    names = sorted(n for n in vars(OFSDTests) if n.startswith('test_'))
    lines = ['# OFSD Test Cases', '', '| ID | Module | Test case | Input / expected | Result |', '|---|---|---|---|---|']
    for n in names:
        parts = [p.strip() for p in getattr(OFSDTests, n).__doc__.split('|')]
        result_txt = 'Fail' if n in failed else 'Pass'
        lines.append(f"| {n.split('_')[1].upper()} | {parts[0]} | {parts[1]} | {' · '.join(parts[2:])} | {result_txt} |")
    passed = len(names) - len(failed)
    lines += ['', f'Result: {passed}/{len(names)} passed. Run with: python3 test_ofsd.py', '']
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'TEST_CASES.md'), 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(lines))

if __name__ == '__main__':
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(OFSDTests)
    res = unittest.TextTestRunner(verbosity=1).run(suite)
    write_report(res)
