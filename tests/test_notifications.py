"""
tests/test_notifications.py — Mixtape

Tests for notification creation when users rate songs.
"""

import pytest
from app import create_app, db
from models import Notification, Song, User
from services.notification_service import rate_song


@pytest.fixture
def app():
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
    with app.app_context():
        db.create_all()
        yield app
        db.drop_all()


def test_rating_friend_song_notifies_original_sharer(app):
    """A new rating on another user's song creates one song_rated notification."""
    with app.app_context():
        sharer = User(username="sharer", email="sharer@example.com")
        rater = User(username="rater", email="rater@example.com")
        db.session.add_all([sharer, rater])
        db.session.flush()

        song = Song(title="Shared Track", artist="Various", shared_by=sharer.id)
        db.session.add(song)
        db.session.commit()

        rate_song(user_id=rater.id, song_id=song.id, score=5)

        notifications = Notification.query.filter_by(
            user_id=sharer.id,
            notification_type="song_rated",
        ).all()

        assert len(notifications) == 1
        assert "rater rated your song 'Shared Track' 5/5." == notifications[0].body


def test_rating_own_song_does_not_create_notification(app):
    """A user rating their own song should not notify themselves."""
    with app.app_context():
        user = User(username="artist", email="artist@example.com")
        db.session.add(user)
        db.session.flush()

        song = Song(title="Own Track", artist="Artist", shared_by=user.id)
        db.session.add(song)
        db.session.commit()

        rate_song(user_id=user.id, song_id=song.id, score=4)

        notifications = Notification.query.filter_by(user_id=user.id).all()

        assert notifications == []
