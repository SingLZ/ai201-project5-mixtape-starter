# Mixtape Bug Hunt Submission

## Milestone 1: Codebase Map

### Main Files

- `app.py`: Defines the Flask application factory. It creates the Flask app, configures SQLAlchemy, initializes the database, and registers the route blueprints for songs, playlists, users, and feed endpoints.

- `models.py`: Defines the SQLAlchemy data model for the app. The main models are `User`, `Song`, `Tag`, `ListeningEvent`, `Rating`, `Playlist`, and `Notification`. It also defines association tables for friendships, song tags, and playlist entries.

- `seed_data.py`: Rebuilds and populates the local SQLite database with sample users, friendships, songs, tags, playlists, listening events, ratings, and notifications. This gives the app test data for reproducing bugs.

- `routes/songs.py`: Defines song-related HTTP endpoints. It handles song search, song detail lookup, rating a song, and recording a listening event. The routes mostly parse request data and delegate logic to service functions.

- `routes/playlists.py`: Defines playlist-related HTTP endpoints. It handles playlist creation, playlist detail lookup, retrieving playlist songs, and adding songs to playlists.

- `routes/users.py`: Defines user-related endpoints. It handles user profile lookup, streak lookup, notification retrieval, and marking notifications as read.

- `routes/feed.py`: Defines feed endpoints. It handles the Friends Listening Now feed and the general activity feed.

- `services/streak_service.py`: Contains listening streak logic. It records listening events and updates a user's streak based on whether the user listened today, yesterday, or after skipping days.

- `services/feed_service.py`: Contains feed-building logic. It finds recent listening events from a user's friends and formats them for the Friends Listening Now and activity feed endpoints.

- `services/search_service.py`: Contains song search logic. It searches songs by title or artist and returns song dictionaries with tags.

- `services/notification_service.py`: Contains notification logic. It creates notifications, retrieves notifications, marks them as read, handles playlist-add notifications, and handles rating songs.

- `services/playlist_service.py`: Contains playlist creation and retrieval logic. It creates playlists, gets playlist metadata, gets playlists created by a user, and retrieves songs in playlist order.

### Data Flow Example: Searching for a Song

1. The client sends a request to `GET /songs/search?q=Crown`.
2. `routes/songs.py` reads the `q` query parameter.
3. The route calls `search_service.search_songs(query)`.
4. `search_service.py` queries the `Song` table and checks whether the song title or artist matches the search text.
5. Each matching `Song` model is converted to a dictionary using `song.to_dict()`.
6. The route returns JSON with a `results` list and a `count`.

### Data Flow Example: Listening to a Song

1. The client sends a request to `POST /songs/<song_id>/listen` with a `user_id` in the JSON body.
2. `routes/songs.py` validates that `user_id` was provided.
3. The route calls `streak_service.record_listening_event(user_id, song_id)`.
4. `record_listening_event()` looks up the user, creates a new `ListeningEvent`, and calls `update_listening_streak()`.
5. `update_listening_streak()` compares the current date with `user.last_listened_at`.
6. The service updates the user's `listening_streak` and `last_listened_at`, then commits the database transaction.
7. The route returns the created listening event as JSON.

### Data Flow Example: Viewing Playlist Songs

1. The client sends a request to `GET /playlists/<playlist_id>/songs`.
2. `routes/playlists.py` receives the playlist ID from the URL.
3. The route calls `playlist_service.get_playlist_songs(playlist_id)`.
4. `get_playlist_songs()` confirms the playlist exists.
5. It queries songs through the `playlist_entries` association table and orders them by the `position` column.
6. The service converts each song to a dictionary and returns the ordered list.
7. The route returns JSON with a `songs` list and a `count`.

### Patterns Noticed

- The app uses a route/service split. Route files handle HTTP request parsing and response formatting. Service files contain the business logic.
- The bugs are intentionally located in the service layer, so endpoint behavior should be traced from a route into its service function.
- SQLAlchemy models are the shared data layer used by both routes and services.
- Many relationships are represented through association tables: friendships, song tags, and playlist entries.
- Playlist ordering is not stored directly on `Song`; it is stored in the `playlist_entries.position` column.
- Notifications are stored as separate `Notification` records with a `notification_type`, body text, creation time, and read flag.
- The app has no `/` homepage route, so a browser request to `http://127.0.0.1:5000/` correctly returns 404.