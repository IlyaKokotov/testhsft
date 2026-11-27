The implementation returns the user's follower count, public repositories,
most frequently used primary repository language or languages (including ties),
and all unique technologies.
It also handles missing users, repositories, followers, GitHub timeouts, and
upstream API errors.


### Setup Steps

Python 3.10 or newer is required. You can create a virtualenv for the project.

#### Backend

Run this from the project root (`github-analyzer`).

```commandline
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn backend.main:app --reload
```

To run the backend tests, install the development dependencies and execute the
suite from the project root:

```commandline
pip install -r requirements-dev.txt
python -m unittest discover -s backend/tests -v
```

#### Frontend

In another terminal, run this from the project root (`github-analyzer`).

```commandline
npm install
npm start
```

Then open `http://localhost:4200`. The backend API and its interactive
documentation are available at `http://127.0.0.1:8000` and
`http://127.0.0.1:8000/docs`.

### Development and production modes

Development mode enables detailed request timing, GitHub API timing, cache
diagnostics, Angular console timing, and FastAPI `/docs`:

```commandline
APP_ENV=development LOG_LEVEL=DEBUG uvicorn backend.main:app --reload
npm run start:debug
```

Production mode uses quieter logs, disables API documentation/debug responses,
and builds the frontend with a relative `/api/user` URL:

```commandline
APP_ENV=production LOG_LEVEL=INFO uvicorn backend.main:app --no-access-log
npm run build
```

Production logging remains enabled at `INFO` level. Application logs contain
the operation name, response status, duration, remaining GitHub rate limit, and
safe result counts such as followers and repositories. Raw GitHub response
bodies, request headers, and authorization credentials are never logged. A
logging filter also redacts Bearer tokens and common GitHub token formats if
they accidentally appear in a message. Uvicorn's default access log is disabled
in the production command because it includes raw query strings; the
application request log records the method and path without query parameters.

Configuration options are documented in `.env.example`. A GitHub token is
optional but recommended for production to increase the API rate limit. Search
results are cached briefly (60 seconds by default), so repeated searches return
quickly while developing.

Run Uvicorn from the project root with `backend.main:app`, as shown above. The
in-memory cache is process-local, so the documented production command uses one
worker. Use a shared external cache before scaling the API to multiple workers.

`GITHUB_BASE_URL` can be changed for tests or a GitHub Enterprise installation.
`GITHUB_API_VERSION` controls the version sent in the
`X-GitHub-Api-Version` header. The client also sends GitHub's recommended
`Accept: application/vnd.github+json` media type; this is part of the API
protocol rather than an environment-specific setting.
`GITHUB_MAX_REPOSITORY_PAGES` limits repository pagination (10 pages, or up to
1,000 repositories, by default) so one search cannot exhaust the API quota.

### REST requests, GraphQL, and rate limits

The current implementation uses GitHub's public REST API and does not require a
token. GitHub exposes profile data and repository data through separate REST
endpoints:

- `GET /users/{username}` returns the profile, follower count, and the number of
  public repositories.
- `GET /users/{username}/repos` returns the repository list and each
  repository's primary language.

The second request is skipped when the profile reports zero public
repositories. Consequently, a missing user or a user without repositories uses
one GitHub request, while a user with repositories normally uses two. Results
are cached to avoid spending the rate limit on repeated searches.

An alternative implementation could use GitHub's GraphQL API to request the
profile, follower count, repositories, and primary languages in one HTTP
request. GraphQL requires authentication with a GitHub token and still requires
pagination when a user has more repositories than a single query requests. REST
was selected here because it keeps the exercise usable without credentials and
matches the task's REST API requirement.

The application does not calculate values such as `rate_remaining=5`. GitHub
returns the current value in the `X-RateLimit-Remaining` response header. It
means that five requests remain in the current rate-limit window for the
requesting IP address or authenticated token. The backend reads that header and
includes it in debug logs. Each REST request can reduce the remaining value, so
a profile request followed by a repository request will normally reduce it by
two. GitHub also returns `X-RateLimit-Limit`, `X-RateLimit-Used`, and
`X-RateLimit-Reset` headers for additional diagnostics.


### Notes

Implementation assumption: "most used language" is calculated by counting the
repositories whose primary language matches. The requirements do not specify
code-volume weighting.
