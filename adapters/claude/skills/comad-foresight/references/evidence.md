# Evidence pack v1

UTF-8 JSON with `topic`, `as_of` (ISO date), `sources` and `predictions`.

Each source has a unique `id`, `title`, `url` (original URL or local source path), `published_at` (ISO date or `unknown`), and `observation` (faithful paraphrase). Optional `event_at` distinguishes event date; `limitations` records access or quality gaps. Keep quotes within source limits.

Each prediction has `claim`, `deadline` (ISO date), `confidence` (qualitative, or probability plus basis), nonempty `source_ids`, `test`, `invalidation`, and `action`. An action should identify an owner/role, next step and trigger where relevant. Optional `counterevidence` records disconfirming observations.

Sources must support premises, not merely share keywords. A URL in a pack does not prove it was opened; record only actually inspected sources and disclose excerpt-only access. Forecasts remain conditional interpretations even when the schema validates.
