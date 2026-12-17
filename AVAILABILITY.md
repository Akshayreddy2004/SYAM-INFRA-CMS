# Free-plan availability

The public React routes use `frontend/vercel.json` so opening or refreshing
`/login` and other application pages works on Vercel.

The CMS availability check runs in GitHub Actions every six hours and can also
be run manually from the repository's Actions tab. It calls `/api/health`, which
executes `SELECT 1` against the configured database without reading or changing
application records. It retries failures to allow for Render cold starts.
No database credentials are stored in the workflow.

These checks provide regular database activity and detect availability failures.
They reduce inactivity-pause risk but do not guarantee free-plan availability.
Supabase determines whether project activity is sufficient. Render can still
sleep between visits, and the first request can take about a minute to respond.
The checks intentionally allow this sleep rather than keep Render running all day.

Review failed runs in GitHub Actions and enable failure notifications in your
GitHub notification settings. Public-repository scheduled workflows are disabled
after 60 days without repository activity; re-enable the workflow from Actions
if that happens. Watch Supabase's inactivity-warning emails as well.

References:
- https://supabase.com/docs/guides/platform/free-project-pausing
- https://render.com/docs/free
- https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule
