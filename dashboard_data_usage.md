# Supabase Dashboard Data Module

Use `shelf_app/dashboard_data.py` when building a new dashboard framework later.

It has no Dash dependency. It only talks to Supabase.

## Basic Usage

```python
from shelf_app.dashboard_data import SupabaseDashboardData

data = SupabaseDashboardData()

# Lightweight list for dashboard landing page
summary = data.fetch_dashboard_summary(limit=500)

# Full detail for one pharmacy + gondola
detail = data.fetch_gondola_detail(
    pharmacy_code="14001",
    gondola_code="I.16",
)

# Latest review status/reason
latest_review = data.fetch_latest_review(
    pharmacy_code="14001",
    gondola_code="I.16",
)

# Review logs
history = data.fetch_review_history(
    pharmacy_code="14001",
    gondola_code="I.16",
    limit=20,
)

# Save admin review
saved = data.save_review(
    pharmacy_code="14001",
    gondola_code="I.16",
    status="accepted",
    reason="Checked by admin",
)
```

## Main Functions

| Function | Purpose |
| --- | --- |
| `fetch_dashboard_summary()` | Lightweight list of consolidated gondola results |
| `fetch_gondola_results()` | Fetch consolidated gondola result rows |
| `fetch_gondola_detail()` | Fetch one gondola with full `reports` JSON |
| `fetch_latest_review()` | Fetch newest review row |
| `fetch_review_history()` | Fetch review logs |
| `save_review()` | Insert admin review |
| `fetch_benchmark()` | Read F1 benchmark |

## Required Environment Variables

```text
SUPABASE_URL
SUPABASE_SERVICE_ROLE_KEY
```

`SUPABASE_ANON_KEY` or `SUPABASE_KEY` also work if your Supabase RLS policy allows the needed access.

## Important

For fastest dashboard loading, make sure `gondola_ai_results` has these columns:

```text
top_image_url
bottom_image_url
```

These columns avoid extra per-gondola lookups into `photo_ai_results`.
