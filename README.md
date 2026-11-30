# Blog API

Blog REST API built with Django.

- Homework 1: project structure, settings and models.
- Homework 2: `seed` command and an admin panel built with Django Unfold.
- Homework 3: Django ORM — realistic seed dates, the `queries` command and 50 ORM queries.

## ERD

![ERD](docs/erd.png)

Mermaid source: [`docs/erd.mmd`](docs/erd.mmd).

## Project structure

```
manage.py
requirements/        base.txt, dev.txt, prod.txt
logs/                log files (ignored by git)
apps/
  auths/             custom user model (email login), user / group admin
  blog/              Category, Tag, Post, Comment, admin, callbacks,
                     seed command, queries.py (50 ORM queries), queries command
templates/admin/     index.html — the dashboard
settings/
  .env               secrets (never committed)
  .env.example       template for .env
  conf.py            reads .env via python-decouple
  base.py            shared settings
  urls.py  wsgi.py  asgi.py
  env/
    local.py         DEBUG=True, SQLite
    prod.py          DEBUG=False, PostgreSQL
```

Load order: `manage.py` -> `settings/env/local.py` -> `settings/base.py` -> `settings/conf.py` -> `settings/.env`.

`manage.py` reads `BLOG_ENV_ID` (`local` or `prod`) and uses `settings.env.local` or `settings.env.prod`.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements/dev.txt
cp settings/.env.example settings/.env   # then set BLOG_SECRET_KEY
python manage.py migrate
python manage.py seed                    # fake data (see "Seeding")
python manage.py createsuperuser
python manage.py runserver
```

Open http://127.0.0.1:8000/admin/ and log in with the superuser you just created.

For production use `requirements/prod.txt` and set `BLOG_ENV_ID=prod` plus the `BLOG_DB_*` variables.

## Environment variables

All variables are prefixed with `BLOG_`.

| Variable             | Description                                      | Default                |
|----------------------|--------------------------------------------------|------------------------|
| `BLOG_ENV_ID`        | `local` or `prod`                                | `local`                |
| `BLOG_SECRET_KEY`    | Django secret key                                | required               |
| `BLOG_ALLOWED_HOSTS` | Comma-separated hosts                            | `localhost,127.0.0.1`  |
| `BLOG_GITHUB_REPO_URL` | Repository link in the admin site dropdown     | `https://github.com`   |
| `BLOG_SQL_LOGGING`   | `true` prints every SQL query (local only)       | `false`                |
| `BLOG_DB_NAME`       | PostgreSQL database name (prod)                  |                        |
| `BLOG_DB_USER`       | PostgreSQL user (prod)                           |                        |
| `BLOG_DB_PASSWORD`   | PostgreSQL password (prod)                       |                        |
| `BLOG_DB_HOST`       | PostgreSQL host (prod)                           | `localhost`            |
| `BLOG_DB_PORT`       | PostgreSQL port (prod)                           | `5432`                 |

## Models

- `auths.User` — `AbstractBaseUser` + `PermissionsMixin`, logs in with `email` (`USERNAME_FIELD`), custom `UserManager` (lowercases the email, hashes the password).
- `blog.Category`, `blog.Tag` — `name` and `slug`, both unique.
- `blog.Post` — author, title, slug, body, optional category, tags, `status` (`draft` / `published`), `created_at`, `updated_at`.
- `blog.Comment` — post, author, body, `created_at`.

## Seeding

`python manage.py seed` fills **all** models with fake data (users, categories, tags, posts, comments).
It needs `faker`, which is installed with `requirements/dev.txt`.

| Argument     | Default | Description                                             |
|--------------|---------|---------------------------------------------------------|
| `--users`    | `20`    | Number of users to create                               |
| `--posts`    | `100`   | Number of posts to create                               |
| `--comments` | `500`   | Number of comments to create                            |
| `--clear`    | off     | Delete existing data first (superusers are **kept**)    |

```
$ python manage.py seed --users 50 --posts 300 --comments 1500
Users:       50 created
Categories:   8 created
Tags:        20 created
Posts:      300 created
Comments:  1500 created
Done in 2.41 seconds
```

What it creates:

- **Users** — Faker names, unique emails (`first.last@example.com`), one hashed password for all of them
  (`SEED_PASSWORD` in `seed.py`), some inactive, a few staff.
- **Categories and tags** — fixed lists of real names (8 and 20); existing ones are skipped.
- **Posts** — unique slugs (`my-post`, `my-post-2`), ~70% published / ~30% draft, ~10% without a category,
  0–5 tags, several paragraphs of text. `created_at` is a random moment in the last 365 days;
  ~30% of posts were edited 1–30 days later (`updated_at`), the others have `updated_at == created_at`.
- **Comments** — only on published posts, 1–3 sentences each, written between the post and now.

Running `seed` twice does not crash. Negative numbers, "posts without users" and "comments without
published posts" stop the command with a clear error before anything is written.

## Queries

`apps/blog/queries.py` has 50 ORM queries (one function for each), from `filter()` to `Subquery` and
`Exists`. The `queries` command runs them and shows the result and the number of SQL queries.

```bash
python manage.py seed --clear               # data for the queries
python manage.py queries                    # all queries except 40-44 (they change the data)
python manage.py queries --number 31        # only query 31 (works for 40-44 too)
python manage.py queries --number 6 --sql   # also print the SQL
```

```
$ python manage.py queries --number 31
#31 categories_with_post_count — 1 SQL query
  Python {'post_count': 16}
  Databases {'post_count': 13}
  Web Development {'post_count': 13}
  Career {'post_count': 12}
  Django {'post_count': 11}
  (8 rows)

$ python manage.py queries --number 6 --sql
#6 has_drafts — 1 SQL query
SELECT 1 AS "a" FROM "blog_post" WHERE "blog_post"."status" = 'draft' LIMIT 1
  True
```

Queries 40–44 change the data (`update`, `delete`, `get_or_create`). To get fresh data run
`python manage.py seed --clear`. The arguments for the queries (slugs, emails, days) are in
`apps/blog/management/commands/queries.py`.

## Admin

The admin uses [Django Unfold](https://unfoldadmin.com/docs/). Highlights:

- **Dashboard** — cards (users, published posts, drafts, comments), posts per category chart,
  top 5 authors, published vs draft progress bars.
- **Sidebar** — Overview, Content (Posts with a drafts badge, Comments, Categories, Tags) and
  "Users & Access" (Users, Groups) for superusers only. `Ctrl+K` / `Cmd+K` searches all models.
- **Posts** — colored status, tags dropdown, comment count, filters (status, category, tags, author,
  date range), tabs All / Published / Drafts, expandable rows with comments, bulk / row / list / detail
  actions, "Save & publish", tabbed edit form with a WYSIWYG editor and paginated comments.
- **Users** — email-based add / change forms, tabs, status labels, Activate / Deactivate actions.
- **Categories and Tags** — auto slug, number of posts; categories expand to show their posts.
- **Comments** — filters with autocomplete and a date range, search, no N+1 queries.

To check for N+1 queries set `BLOG_SQL_LOGGING=true` in `settings/.env` and watch the console: the number
of queries must be the same for 10 and for 100 rows.

### Screenshots

Dashboard:

![Dashboard](docs/screenshots/dashboard.png)

Post list with filters open:

![Post list](docs/screenshots/post-list-filters.png)

Post edit page:

![Post edit page](docs/screenshots/post-edit.png)

User list:

![User list](docs/screenshots/user-list.png)

## Tests

```bash
python manage.py test
```

## Linting

```bash
ruff check .
```

## Git workflow

Every homework lives in its own branch, is merged into `main` and the branch is **not** deleted.

```bash
git checkout main
git checkout -b hw3    # hw1, hw2, hw3 ... one branch per homework
# ... work, commit ...
git checkout main
git merge hw3          # do not delete hw3
```
