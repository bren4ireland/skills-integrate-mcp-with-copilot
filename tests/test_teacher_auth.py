import asyncio
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src import auth
from src.app import activities, app


async def request(method, path, *, body=None, cookie=None, origin=None):
    headers = [(b"host", b"testserver")]
    if body is not None:
        headers.append((b"content-type", b"application/json"))
    if cookie:
        headers.append((b"cookie", cookie.encode()))
    if origin:
        headers.append((b"origin", origin.encode()))
    encoded = json.dumps(body).encode() if body is not None else b""
    scope = {
        "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
        "method": method, "scheme": "http", "path": path.split("?")[0],
        "raw_path": path.split("?")[0].encode(),
        "query_string": path.partition("?")[2].encode(), "headers": headers,
        "client": ("127.0.0.1", 1234), "server": ("testserver", 80),
        "root_path": "",
    }
    messages = []
    received = False

    async def receive():
        nonlocal received
        if not received:
            received = True
            return {"type": "http.request", "body": encoded, "more_body": False}
        return {"type": "http.disconnect"}

    async def send(message):
        messages.append(message)

    await app(scope, receive, send)
    start = messages[0]
    return start["status"], dict(start["headers"]), json.loads(messages[1]["body"])


class TeacherAuthTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        path = Path(self.directory.name) / "teachers.json"
        salt = b"test-salt-123456"
        digest = hashlib.pbkdf2_hmac("sha256", b"password", salt, auth.ITERATIONS)
        path.write_text(json.dumps({"teacher": f"{salt.hex()}:{digest.hex()}"}))
        patcher = patch.object(auth, "credentials_path", path)
        patcher.start()
        self.addCleanup(patcher.stop)
        auth.sessions.clear()
        self.original = activities["Chess Club"]["participants"][:]
        self.addCleanup(self.restore)

    def restore(self):
        activities["Chess Club"]["participants"][:] = self.original
        auth.sessions.clear()

    def call(self, method, path, **kwargs):
        return asyncio.run(request(method, path, **kwargs))

    def test_public_read_and_teacher_only_changes(self):
        self.assertEqual(self.call("GET", "/activities")[0], 200)
        signup = "/activities/Chess Club/signup?email=new%40school.edu"
        self.assertEqual(self.call("POST", signup)[0], 401)
        self.assertEqual(
            self.call("DELETE", "/activities/Chess Club/unregister?email=michael%40mergington.edu")[0],
            401,
        )
        self.assertNotIn("new@school.edu", activities["Chess Club"]["participants"])

    def test_login_change_logout_and_origin(self):
        login = {"username": "teacher", "password": "password"}
        self.assertEqual(self.call("POST", "/auth/login", body={**login, "password": "wrong"})[0], 401)
        status, headers, _ = self.call("POST", "/auth/login", body=login)
        self.assertEqual(status, 200)
        cookie = headers[b"set-cookie"].decode().split(";", 1)[0]
        self.assertIn("HttpOnly", headers[b"set-cookie"].decode())
        signup = "/activities/Chess Club/signup?email=new%40school.edu"
        self.assertEqual(self.call("POST", signup, cookie=cookie, origin="http://evil.example")[0], 403)
        self.assertEqual(self.call("POST", signup, cookie=cookie, origin="http://testserver")[0], 200)
        self.assertEqual(self.call("DELETE", "/activities/Chess Club/unregister?email=new%40school.edu", cookie=cookie)[0], 200)
        self.assertEqual(self.call("POST", "/auth/logout", cookie=cookie)[0], 200)
        self.assertEqual(self.call("POST", signup, cookie=cookie)[0], 401)

    def test_missing_credentials_is_reported(self):
        auth.credentials_path.unlink()
        status, _, body = self.call("POST", "/auth/login", body={"username": "teacher", "password": "password"})
        self.assertEqual(status, 503)
        self.assertEqual(body["detail"], "Teacher credentials are unavailable")


if __name__ == "__main__":
    unittest.main()
