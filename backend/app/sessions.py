"""Server-side sessions for Flask.

The browser cookie stores a random id. The signed-in user id is stored in
the server_sessions table, which is why this is a server-side session.
"""

import json
import secrets
from datetime import datetime, timezone

from flask import session as flask_session
from flask.sessions import SessionInterface, SessionMixin
from werkzeug.datastructures import CallbackDict

from app import db


class ServerSessionRecord(db.Model):
    """One server-side session row. The primary key is the cookie value."""

    __tablename__ = "server_sessions"

    id = db.Column(db.String(64), primary_key=True)
    data = db.Column(db.Text, nullable=False)
    expiry = db.Column(db.DateTime(timezone=True), nullable=False)


class ServerSession(CallbackDict, SessionMixin):
    """Session dictionary plus the id of its database row."""

    modified = False

    def __init__(self, initial=None, sid=None):
        def on_update(self):
            self.modified = True

        super().__init__(initial or {}, on_update)
        self.sid = sid
        self.discard_sid = None
        self.modified = False


class ServerSideSessionInterface(SessionInterface):
    """Load and save Flask sessions in the database."""

    def open_session(self, app, request):
        sid = request.cookies.get(self.get_cookie_name(app))
        if not sid:
            return ServerSession()

        record = db.session.get(ServerSessionRecord, sid)
        if record is None:
            return ServerSession()

        expiry = record.expiry
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)
        if expiry <= datetime.now(timezone.utc):
            db.session.delete(record)
            db.session.commit()
            return ServerSession()

        try:
            data = json.loads(record.data)
        except (TypeError, ValueError):
            return ServerSession()
        if not isinstance(data, dict):
            return ServerSession()
        return ServerSession(data, sid=sid)

    def save_session(self, app, session, response):
        name = self.get_cookie_name(app)
        domain = self.get_cookie_domain(app)
        path = self.get_cookie_path(app)
        secure = self.get_cookie_secure(app)
        partitioned = self.get_cookie_partitioned(app)
        samesite = self.get_cookie_samesite(app)
        httponly = self.get_cookie_httponly(app)

        if session.accessed:
            response.vary.add("Cookie")

        if not session:
            if session.modified:
                self._delete_record(session.sid)
                response.delete_cookie(
                    name,
                    domain=domain,
                    path=path,
                    secure=secure,
                    partitioned=partitioned,
                    samesite=samesite,
                    httponly=httponly,
                )
                response.vary.add("Cookie")
            return

        if not self.should_set_cookie(app, session):
            return

        sid = session.sid or secrets.token_urlsafe(32)
        session.sid = sid
        if session.discard_sid and session.discard_sid != sid:
            self._delete_record(session.discard_sid)

        expires_at = datetime.now(timezone.utc) + app.permanent_session_lifetime
        record = db.session.get(ServerSessionRecord, sid)
        payload = json.dumps(dict(session))
        if record is None:
            record = ServerSessionRecord(id=sid, data=payload, expiry=expires_at)
            db.session.add(record)
        else:
            record.data = payload
            record.expiry = expires_at
        db.session.commit()

        response.set_cookie(
            name,
            sid,
            expires=self.get_expiration_time(app, session),
            httponly=httponly,
            domain=domain,
            path=path,
            secure=secure,
            partitioned=partitioned,
            samesite=samesite,
        )
        response.vary.add("Cookie")

    def _delete_record(self, sid):
        if not sid:
            return
        record = db.session.get(ServerSessionRecord, sid)
        if record is None:
            return
        db.session.delete(record)
        db.session.commit()


def login_session(user_id):
    """Start a new server-side session for this user.

    The previous session id is dropped so a visitor cannot keep an old id
    and reuse it after signing in.
    """
    old_sid = flask_session.sid
    flask_session.clear()
    flask_session.sid = None
    flask_session.discard_sid = old_sid
    flask_session["user_id"] = user_id


def logout_session():
    """End the current session. Saving the empty session deletes its row."""
    flask_session.clear()
