## AI Usage

I used AI as a code-reading and debugging assistant during this project. During codebase orientation, I used it to summarize the role of the Flask route files, service files, SQLAlchemy models, and seed data, then verified those summaries by reading the files myself and tracing routes into service functions.

For debugging, I used AI to help structure the investigation path for the three bugs I chose. For the streak issue, AI helped focus the trace from `routes/songs.py` into `services/streak_service.py` and explained the relevance of Python's weekday numbering, but I verified the diagnosis by running a controlled Saturday-to-Sunday reproduction. For the notification issue, AI helped compare the working playlist notification path against the rating path, but I confirmed the missing `create_notification()` behavior by reading `notification_service.py` and checking the database state after a rating. For the playlist issue, AI helped identify the likely off-by-one pattern, but I verified the exact cause by reading the `songs[:-1]` return statement and comparing the playlist entry count against the service response.

AI also helped draft focused reproduction steps and regression-test ideas. I did not rely on AI output alone as proof of correctness; I verified each fix by running the focused tests and checking the behavior that originally reproduced each bug.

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


## Milestone 2: Bug Reproduction Notes

### Issue #1: My listening streak keeps resetting

**How I reproduced it:**  
I reproduced this with a controlled date sequence using the streak service directly. I created a test user, called `update_listening_streak()` with Saturday June 15, 2024, then called it again with Sunday June 16, 2024.

**Input / condition:**  
- First listen: Saturday, 2024-06-15
- Second listen: Sunday, 2024-06-16
- These are consecutive calendar days.

**Expected behavior:**  
The streak should increment from 1 to 2.

**Actual behavior:**  
The streak stayed at or reset to 1 on Sunday.

**Reproduction status:**  
Reproduced before making code changes.

---

### Issue #4: I got notified when a friend added my song to a playlist but not when they rated it

**How I reproduced it:**  
I used the seeded data and submitted a rating request through the song rating endpoint. I had `nova` rate the song `Crown Heights Anthem`, which was originally shared by `simone`. Then I checked `simone`'s notifications.

**Input / condition:**  
- Rater: `nova`
- Song: `Crown Heights Anthem`
- Original sharer: `simone`
- Request: `POST /songs/<song_id>/rate` with score `5`

**Expected behavior:**  
The original sharer should receive a `song_rated` notification.

**Actual behavior:**  
The rating was saved successfully, but no `song_rated` notification was created for the original sharer.

**Reproduction status:**  
Reproduced before making code changes.

---

### Issue #5: The last song in a playlist never shows up

**How I reproduced it:**  
I used the seeded `Late Night Vibes` playlist and requested its songs through `GET /playlists/<playlist_id>/songs`. I compared the number of rows in the `playlist_entries` table with the number of songs returned by the API.

**Input / condition:**  
- Playlist: `Late Night Vibes`
- Database playlist entry count: 7
- Endpoint: `GET /playlists/<playlist_id>/songs`

**Expected behavior:**  
The endpoint should return all 7 songs.

**Actual behavior:**  
The endpoint returned only 6 songs. The final playlist song was missing.

**Reproduction status:**  
Reproduced before making code changes.

## Milestone 3: Root Cause Analysis Entries

### Issue #1: My listening streak keeps resetting

**How I reproduced it:**  
I reproduced the bug directly in `services/streak_service.py` by calling `update_listening_streak()` with controlled dates. A test user listened on Saturday June 15, 2024, and then on Sunday June 16, 2024. These dates are consecutive calendar days, so the streak should have gone from 1 to 2. Instead, it stayed at 1.

**How I found the root cause:**  
I traced the listening flow from `POST /songs/<song_id>/listen` in `routes/songs.py` to `record_listening_event()` in `services/streak_service.py`, then into `update_listening_streak()`. The suspicious branch was the consecutive-day branch because the reproduction case had `days_since_last == 1`, but the streak still did not increment. The exact cause became clear when I saw that the branch also checked `today.weekday() != 6`.

**The root cause:**  
`datetime.weekday()` returns `6` for Sunday. The code only incremented the streak when `days_since_last == 1 and today.weekday() != 6`. That means a Saturday-to-Sunday listen was treated as a reset case even though it was exactly one calendar day later. The service rules say consecutive calendar days should increment the streak, so excluding Sunday was incorrect.

**Your fix and side-effect check:**  
I changed the consecutive-day condition to only check `days_since_last == 1`. This preserves the intended behavior: same-day listens do not double count, consecutive days increment, and skipped days reset to 1. I checked the focused streak tests, including first listen, same-day listen, Monday-to-Tuesday, skipped-day reset, and Saturday-to-Sunday.

**AI usage note:**  
AI helped confirm the navigation path and explain why the Sunday condition was suspicious. I verified the diagnosis by reading `update_listening_streak()` and running the controlled Saturday/Sunday reproduction.

---

### Issue #4: I got notified when a friend added my song to a playlist but not when they rated it

**How I reproduced it:**  
I created two users, had one user share a song, then had the other user rate that song with `rate_song(user_id, song_id, 5)`. After the rating was saved, I queried `Notification` records for the original song sharer. The rating existed, but there was no `song_rated` notification.

**How I found the root cause:**  
I traced the route from `POST /songs/<song_id>/rate` in `routes/songs.py` to `rate_song()` in `services/notification_service.py`. Then I compared `rate_song()` with `add_to_playlist()` in the same service file. `add_to_playlist()` explicitly calls `create_notification()` for the original song sharer. `rate_song()` validated the score, looked up the song and user, inserted or updated the `Rating`, and committed it, but never created a notification.

**The root cause:**  
The rating code path was missing the notification side effect. `rate_song()` saved the rating but did not create a `Notification` for `song.shared_by`, even though the app's notification pattern already existed in `add_to_playlist()`. Because no notification row was inserted, the sharer had no way to see that a friend rated their song.

**Your fix and side-effect check:**  
I added notification creation after a new rating is successfully committed. If the rating is new and the rater is not the original song sharer, `rate_song()` calls `create_notification()` with type `song_rated`. I avoided self-notifications by checking `song.shared_by != user_id`. I also limited notification creation to new ratings so editing an existing rating does not spam duplicate notifications. I added focused regression tests for friend ratings and self-ratings.

**AI usage note:**  
AI helped compare the structure of the working playlist notification path against the rating path. I verified the missing call by reading `notification_service.py` and adding regression tests around the expected notification behavior.

---

### Issue #5: The last song in a playlist never shows up

**How I reproduced it:**  
I reproduced this with a playlist containing 5 songs. Calling `get_playlist_songs(playlist_id)` returned only 4 songs. The returned titles were ordered correctly, but the final track was missing.

**How I found the root cause:**  
I traced the playlist flow from `GET /playlists/<playlist_id>/songs` in `routes/playlists.py` to `get_playlist_songs()` in `services/playlist_service.py`. The SQLAlchemy query correctly joined `Song` to `playlist_entries`, filtered by playlist ID, and ordered by `playlist_entries.position`. The bug was not in the query. The specific cause was the return statement: `return [song.to_dict() for song in songs[:-1]]`.

**The root cause:**  
The code used the slice `songs[:-1]`, which means every song except the last one. That created an off-by-one error after the query had already returned the correct full list. Any non-empty playlist would lose its final song in the service response.

**Your fix and side-effect check:**  
I changed the return statement to iterate over `songs` instead of `songs[:-1]`. This returns every queried song while preserving the existing database ordering by playlist position. I checked that multi-song playlists return all songs, order is preserved, and empty playlists still return an empty list.

**AI usage note:**  
AI helped identify the likely boundary pattern to inspect, but I confirmed the root cause by reading the exact return statement in `get_playlist_songs()` and running the focused playlist tests.
