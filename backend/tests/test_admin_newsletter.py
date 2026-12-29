"""Role checks and recipient selection without production DB or mail delivery."""
import sqlite3
import unittest
from contextlib import contextmanager
from unittest.mock import patch
from fastapi import Depends, FastAPI, Response
from fastapi.testclient import TestClient
from backend.core import auth
from backend.subscriptions.members import MemberBody, write_members
from backend.subscriptions.publication import recipients_for_subscription


class AdminNewsletterTests(unittest.TestCase):
    def test_newsletter_and_admin_role_boundaries(self):
        app = FastAPI()
        @app.get('/newsletter')
        def newsletter(user=Depends(auth.member_user)):
            return {'user_id': user['user_id']}
        @app.get('/admin')
        def admin(user=Depends(auth.admin_user)):
            return {'user_id': user['user_id']}
        client = TestClient(app)
        self.assertEqual(client.get('/newsletter').status_code, 401)
        for is_admin in [False, True]:
            with self.subTest(is_admin=is_admin):
                user = {'user_id': 'test-admin' if is_admin else 'test-member', 'is_admin': is_admin, 'must_change_password': False}
                app.dependency_overrides[auth.current_user] = lambda: user
                response = client.get('/newsletter')
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()['user_id'], user['user_id'])
                self.assertEqual(client.get('/admin').status_code, 200 if is_admin else 403)
                user['must_change_password'] = True
                self.assertEqual(client.get('/newsletter').status_code, 403)
        app.dependency_overrides.clear()
        self.assertEqual(client.get('/admin').status_code, 401)

    def test_admin_is_selectable_and_receives_active_subscription(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.row_factory = sqlite3.Row
        db.executescript('''
          CREATE TABLE users(user_id TEXT,employee_id TEXT,full_name TEXT,email TEXT,is_admin BOOLEAN,is_active BOOLEAN,team_id TEXT,role_id TEXT);
          CREATE TABLE teams(team_id TEXT,name TEXT);
          CREATE TABLE roles(role_id TEXT,name TEXT);
          CREATE TABLE subscription_members(member_id TEXT,subscription_id TEXT,member_type TEXT,user_id TEXT,email_address TEXT,created_at TEXT,status TEXT DEFAULT 'active');
          INSERT INTO teams VALUES('team','Test');
          INSERT INTO roles VALUES('role','Test');
          INSERT INTO users VALUES('admin','a','Admin','admin@example.com',TRUE,TRUE,'team','role');
          INSERT INTO users VALUES('member','m','Member','member@example.com',FALSE,TRUE,'team','role');
          INSERT INTO users VALUES('inactive','i','Inactive','inactive@example.com',TRUE,FALSE,'team','role');
        ''')
        @contextmanager
        def connection():
            yield db
        with patch.object(auth, 'database', connection):
            directory = auth.user_directory(Response(), user={'user_id': 'admin'})
        self.assertEqual({row['user_id'] for row in directory}, {'admin', 'member'})
        write_members(db, 'sub', [MemberBody(member_type='internal', user_id='admin'), MemberBody(member_type='internal', user_id='member')])
        self.assertEqual({r['user_id'] for r in recipients_for_subscription(db, 'sub')}, {'admin', 'member'})
        db.execute("UPDATE users SET is_active=FALSE WHERE user_id='admin'")
        self.assertEqual({r['user_id'] for r in recipients_for_subscription(db, 'sub')}, {'member'})
        with self.assertRaises(auth.HTTPException) as error:
            write_members(db, 'sub', [MemberBody(member_type='internal', user_id='inactive')])
        self.assertEqual(error.exception.status_code, 422)

if __name__ == '__main__':
    unittest.main()
