"""Supabase data access for dashboard-style clients.

This module intentionally has no Dash imports. It can be reused later by
FastAPI, React/Next.js API routes, Streamlit, or any other admin frontend.
"""
import os
from pathlib import Path
from typing import List, Optional
from uuid import UUID

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None

try:
    from supabase import create_client
except ImportError:
    create_client = None


DEFAULT_GONDOLA_RESULT_TABLE = "gondola_ai_results"


def normalize_review_status(status: str) -> str:
    """Return the dashboard's canonical review status value."""
    value = str(status or "").strip().lower()
    if value == "accepted":
        return "approved"
    if value in {"pending", "approved", "rejected"}:
        return value
    return "pending"


def _load_env() -> None:
    if load_dotenv:
        load_dotenv(override=False)
        worker_env = Path(__file__).resolve().parent / "worker" / ".env"
        if worker_env.exists():
            load_dotenv(worker_env, override=False)


class SupabaseDashboardData:
    """Read/write Supabase data needed by an admin result dashboard."""

    def __init__(self, gondola_result_table: Optional[str] = None):
        _load_env()
        if create_client is None:
            raise RuntimeError("supabase package is not installed. Install it with `pip install supabase`.")

        url = os.getenv("SUPABASE_URL")
        key = (
            os.getenv("SUPABASE_SERVICE_ROLE_KEY")
            or os.getenv("SUPABASE_ANON_KEY")
            or os.getenv("SUPABASE_KEY")
        )
        if not url or not key:
            raise RuntimeError(
                "Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY, SUPABASE_ANON_KEY, "
                "or SUPABASE_KEY in .env or cloud env vars."
            )

        self.client = create_client(url, key)
        self.gondola_result_table = (
            gondola_result_table
            or os.getenv("SUPABASE_GONDOLA_RESULT_TABLE")
            or DEFAULT_GONDOLA_RESULT_TABLE
        )

    def fetch_gondola_results(
        self,
        limit: int = 500,
        pharmacy_code: str = None,
        gondola_code: str = None,
        include_reports: bool = True,
    ) -> List[dict]:
        """Fetch latest consolidated gondola results for dashboard listing."""
        if not hasattr(self, "_has_image_urls"):
            self._has_image_urls = True

        select_cols = "*"
        if not include_reports:
            cols = [
                "id", "pharmacy_code", "gondola_code", "coverage", "overall_f1", "metrics",
                "top_photo_result_id", "bottom_photo_result_id",
                "top_created_at", "bottom_created_at", "created_at", "updated_at"
            ]
            if self._has_image_urls:
                cols.extend(["top_image_url", "bottom_image_url"])
            select_cols = ",".join(cols)

        query = self.client.table(self.gondola_result_table).select(select_cols)
        if pharmacy_code:
            query = query.eq("pharmacy_code", str(pharmacy_code))
        if gondola_code:
            query = query.eq("gondola_code", str(gondola_code).strip().upper())

        try:
            response = query.order("updated_at", desc=True).limit(limit).execute()
        except Exception as e:
            err_msg = str(e)
            if "top_image_url" in err_msg or "bottom_image_url" in err_msg or "42703" in err_msg:
                self._has_image_urls = False
                cols = [
                    "id", "pharmacy_code", "gondola_code", "coverage", "overall_f1", "metrics",
                    "top_photo_result_id", "bottom_photo_result_id",
                    "top_created_at", "bottom_created_at", "created_at", "updated_at"
                ]
                select_cols = ",".join(cols)
                query = self.client.table(self.gondola_result_table).select(select_cols)
                if pharmacy_code:
                    query = query.eq("pharmacy_code", str(pharmacy_code))
                if gondola_code:
                    query = query.eq("gondola_code", str(gondola_code).strip().upper())
                response = query.order("updated_at", desc=True).limit(limit).execute()
            else:
                raise e

        rows = response.data or []
        for row in rows:
            row["source_images"] = source_images_from_gondola_result(row)
        return rows

    def fetch_gondola_detail(self, pharmacy_code: str, gondola_code: str) -> Optional[dict]:
        """Fetch one consolidated gondola result including full report JSON."""
        rows = self.fetch_gondola_results(
            limit=1,
            pharmacy_code=pharmacy_code,
            gondola_code=gondola_code,
            include_reports=True,
        )
        if not rows:
            return None
        row = rows[0]

        # Always try to resolve image URLs from photo_ai_results.
        # The main table may not have top_image_url/bottom_image_url columns.
        top_id = row.get("top_photo_result_id")
        bottom_id = row.get("bottom_photo_result_id")
        has_top_url = bool(row.get("top_image_url"))
        has_bottom_url = bool(row.get("bottom_image_url"))

        if (top_id and not has_top_url) or (bottom_id and not has_bottom_url):
            photo_ids = [str(pid) for pid in (top_id, bottom_id) if pid]
            try:
                uuid_ids = []
                numeric_ids = []
                for pid in photo_ids:
                    try:
                        UUID(pid)
                        uuid_ids.append(pid)
                    except ValueError:
                        numeric_ids.append(pid)

                photo_rows = []
                if uuid_ids:
                    res = (
                        self.client.table("photo_ai_results")
                        .select("photo_id,image_url")
                        .in_("photo_id", uuid_ids)
                        .execute()
                    )
                    photo_rows.extend(res.data or [])
                    res = (
                        self.client.table("photo_ai_results")
                        .select("job_id,image_url")
                        .in_("job_id", uuid_ids)
                        .execute()
                    )
                    photo_rows.extend(res.data or [])
                if numeric_ids:
                    res = (
                        self.client.table("photo_ai_results")
                        .select("id,image_url")
                        .in_("id", numeric_ids)
                        .execute()
                    )
                    photo_rows.extend(res.data or [])

                url_map = {
                    str(item.get("photo_id") or item.get("job_id") or item.get("id")): item["image_url"]
                    for item in photo_rows
                    if item.get("image_url")
                }
                if top_id and str(top_id) in url_map:
                    row["top_image_url"] = url_map[str(top_id)]
                if bottom_id and str(bottom_id) in url_map:
                    row["bottom_image_url"] = url_map[str(bottom_id)]
                row["source_images"] = source_images_from_gondola_result(row)
            except Exception as e:
                import logging
                logging.getLogger("dashboard_data").warning(f"Could not resolve image URLs from photo_ai_results: {e}")

        return row

    def fetch_dashboard_summary(self, limit: int = 500) -> dict:
        """Fetch lightweight records and return simple summary counts."""
        rows = self.fetch_gondola_results(limit=limit, include_reports=False)
        pharmacies = {str(row.get("pharmacy_code") or "") for row in rows if row.get("pharmacy_code")}
        image_count = sum(len(row.get("source_images") or []) for row in rows)
        return {
            "gondola_count": len(rows),
            "pharmacy_count": len(pharmacies),
            "image_count": image_count,
            "rows": rows,
        }

    def fetch_gondola_inventory_counts(self) -> dict:
        """Count master gondolas from gondolas_new by pharmacy code."""
        try:
            def fetch_all(table_name: str, select_cols: str) -> List[dict]:
                page_size = 1000
                start = 0
                rows = []
                while True:
                    response = (
                        self.client.table(table_name)
                        .select(select_cols)
                        .range(start, start + page_size - 1)
                        .execute()
                    )
                    batch = response.data or []
                    rows.extend(batch)
                    if len(batch) < page_size:
                        break
                    start += page_size
                return rows

            gondolas = fetch_all("gondolas_new", "id,pharmacy_code")

            by_pharmacy = {}
            for gondola in gondolas:
                pharmacy_code = str(gondola.get("pharmacy_code") or "").strip()
                if not pharmacy_code:
                    continue
                by_pharmacy[pharmacy_code] = by_pharmacy.get(pharmacy_code, 0) + 1

            return {
                "total": sum(by_pharmacy.values()),
                "by_pharmacy": by_pharmacy,
            }
        except Exception as e:
            import logging
            logging.getLogger("dashboard_data").warning(f"Could not fetch gondola inventory counts from gondolas_new: {e}")
            return {"total": 0, "by_pharmacy": {}}

    def fetch_planogram_drafts(self, gondola_code: str) -> List[dict]:
        """Fetch planogram draft images matching a gondola code."""
        code = str(gondola_code or "").strip().upper()
        if not code:
            return []

        try:
            candidate_codes = [code]
            if code.endswith("-LR") or code.endswith("-RL"):
                candidate_codes.append(code.rsplit("-", 1)[0])

            seen_codes = set()
            for candidate in candidate_codes:
                if candidate in seen_codes:
                    continue
                seen_codes.add(candidate)
                response = (
                    self.client.table("plano_drafts")
                    .select("id,gondola_code,image_url")
                    .ilike("gondola_code", candidate)
                    .execute()
                )
                rows = response.data or []
                if rows:
                    return rows

            response = (
                self.client.table("plano_drafts")
                .select("id,gondola_code,image_url")
                .ilike("gondola_code", f"{code}-%")
                .execute()
            )
            rows = response.data or []
            if rows:
                return rows

            return []
        except Exception as e:
            import logging
            logging.getLogger("dashboard_data").warning(f"Could not fetch plano_drafts for {code}: {e}")
            return []

    def fetch_latest_review(self, pharmacy_code: str, gondola_code: str) -> Optional[dict]:
        """Fetch newest review row for a pharmacy and gondola."""
        reviews = self.fetch_review_history(pharmacy_code, gondola_code, limit=1)
        return reviews[0] if reviews else None

    def fetch_review_history(self, pharmacy_code: str, gondola_code: str, limit: int = 20) -> List[dict]:
        """Fetch newest review rows for a pharmacy and gondola."""
        pharmacy_id, gondola_id = self.resolve_pharmacy_gondola_ids(pharmacy_code, gondola_code)
        response = (
            self.client.table("gondola_reviews")
            .select("*")
            .eq("pharmacy_id", pharmacy_id)
            .eq("gondola_id", gondola_id)
            .order("created_at", desc=True)
            .limit(limit)
            .execute()
        )
        return response.data or []

    def save_review(
        self,
        pharmacy_code: str,
        gondola_code: str,
        status: str,
        reason: str = "",
        reviewed_by: str = None,
    ) -> dict:
        """Insert a manual admin review row and return the inserted record."""
        raw_status = str(status or "").strip().lower()
        if raw_status not in {"pending", "approved", "accepted", "rejected"}:
            raise ValueError("Review status must be pending, approved, or rejected.")
        status_value = normalize_review_status(raw_status)
        db_status_value = "accepted" if status_value == "approved" else status_value

        pharmacy_id, gondola_id = self.resolve_pharmacy_gondola_ids(pharmacy_code, gondola_code)
        payload = {
            "pharmacy_id": pharmacy_id,
            "gondola_id": gondola_id,
            "status": db_status_value,
            "reason": (reason or "").strip() or None,
        }
        if reviewed_by:
            try:
                payload["reviewed_by"] = str(UUID(str(reviewed_by)))
            except (TypeError, ValueError):
                pass

        response = self.client.table("gondola_reviews").insert(payload).execute()
        saved = (response.data or [payload])[0]
        saved["status"] = normalize_review_status(saved.get("status"))
        return saved

    def fetch_all_latest_review_statuses(self) -> dict:
        """Batch-fetch all latest review statuses in 3 DB calls total.

        Returns a nested dict: {pharmacy_code: {gondola_code: {status, reason}}}
        """
        try:
            # 1. All reviews newest-first
            reviews_resp = (
                self.client.table("gondola_reviews")
                .select("gondola_id,pharmacy_id,status,reason,created_at")
                .order("created_at", desc=True)
                .limit(5000)
                .execute()
            )
            reviews = reviews_resp.data or []

            # Keep only the latest review per gondola_id
            latest_by_gondola: dict = {}
            for rev in reviews:
                gid = rev["gondola_id"]
                if gid not in latest_by_gondola:
                    latest_by_gondola[gid] = rev

            if not latest_by_gondola:
                return {}

            # 2. Only the referenced gondolas/pharmacies, avoiding Supabase row caps
            # on broad table scans.
            gondola_ids = list(latest_by_gondola.keys())
            pharmacy_ids = list({
                rev.get("pharmacy_id")
                for rev in latest_by_gondola.values()
                if rev.get("pharmacy_id")
            })

            gondolas_resp = (
                self.client.table("gondolas")
                .select("id,gondola_code,pharmacy_id")
                .in_("id", gondola_ids)
                .execute()
            )
            gondola_map = {g["id"]: g for g in (gondolas_resp.data or [])}

            # 3. Only the referenced pharmacies to map pharmacy_id -> pharmacy_code
            pharms_resp = (
                self.client.table("pharmacies")
                .select("id,pharmacy_code")
                .in_("id", pharmacy_ids)
                .execute()
            )
            pharm_map = {p["id"]: p["pharmacy_code"] for p in (pharms_resp.data or [])}

            # Build result
            result: dict = {}
            for gondola_id, rev in latest_by_gondola.items():
                gondola = gondola_map.get(gondola_id)
                if not gondola:
                    continue
                pharmacy_code = pharm_map.get(rev.get("pharmacy_id")) or pharm_map.get(gondola["pharmacy_id"])
                if not pharmacy_code:
                    continue
                gondola_code = gondola["gondola_code"]
                result.setdefault(str(pharmacy_code), {})[gondola_code] = {
                    "status": normalize_review_status(rev.get("status")),
                    "reason": rev.get("reason") or "",
                }

            return result
        except Exception as e:
            import logging
            logging.getLogger("dashboard_data").error(f"fetch_all_latest_review_statuses failed: {e}")
            return {}

    def fetch_benchmark(self) -> float:
        """Return current benchmark F1 threshold."""
        response = self.client.table("benchmark").select("f1_score").limit(1).execute()
        if not response.data:
            return 0.8
        try:
            return float(response.data[0].get("f1_score"))
        except Exception:
            return 0.8

    def resolve_pharmacy_gondola_ids(self, pharmacy_code: str, gondola_code: str) -> tuple:
        """Resolve code values into Supabase UUIDs used by gondola_reviews."""
        pharmacy = (
            self.client.table("pharmacies")
            .select("id")
            .eq("pharmacy_code", str(pharmacy_code))
            .limit(1)
            .execute()
        )
        if not pharmacy.data:
            raise ValueError(f"Pharmacy not found for code {pharmacy_code}.")

        pharmacy_id = pharmacy.data[0]["id"]
        gcode = str(gondola_code).strip().upper()
        try:
            gondola = (
                self.client.table("gondolas")
                .select("id")
                .eq("gondola_code", gcode)
                .eq("pharmacy_id", pharmacy_id)
                .limit(1)
                .execute()
            )
        except Exception:
            gondola = None

        if not gondola or not gondola.data:
            gondola = (
                self.client.table("gondolas")
                .select("id")
                .eq("gondola_code", gcode)
                .limit(1)
                .execute()
            )
        if not gondola.data:
            raise ValueError(f"Gondola not found for code {gondola_code}.")

        return pharmacy_id, gondola.data[0]["id"]


def source_images_from_gondola_result(row: dict) -> List[dict]:
    """Build source image objects from gondola_ai_results columns."""
    images = []
    for section, url_key, created_key, result_key in [
        ("TOP_HALF", "top_image_url", "top_created_at", "top_photo_result_id"),
        ("BOTTOM_HALF", "bottom_image_url", "bottom_created_at", "bottom_photo_result_id"),
    ]:
        image_url = row.get(url_key)
        if image_url:
            images.append(
                {
                    "section": section,
                    "image_url": image_url,
                    "created_at": row.get(created_key),
                    "photo_result_id": row.get(result_key),
                }
            )
    return images
