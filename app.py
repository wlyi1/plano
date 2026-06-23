import os
import sys
import logging
from typing import Optional
from fastapi import FastAPI, Request, HTTPException, Query
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("dashboard_app")

# Add current directory to path to ensure dashboard_data is importable
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

# Try importing SupabaseDashboardData
MOCK_MODE = False
try:
    from dashboard_data import SupabaseDashboardData, normalize_review_status
    # Test if it can initialize or if env vars are missing
    try:
        data_client = SupabaseDashboardData()
        logger.info("Successfully connected to Supabase Database.")
    except Exception as e:
        logger.warning(f"Failed to initialize Supabase connection ({e}). Running in MOCK DATA MODE.")
        MOCK_MODE = True
        data_client = None
except Exception as e:
    logger.warning(f"Could not import dashboard_data or install dependencies ({e}). Running in MOCK DATA MODE.")
    MOCK_MODE = True
    data_client = None

# Initialize FastAPI App
app = FastAPI(title="Plano Image Shelf Audit Dashboard")

# Set up templates directory
templates = Jinja2Templates(directory=os.path.join(current_dir, "templates"))

# --- MOCK DATA STORE ---
# Used if MOCK_MODE is True
MOCK_BENCHMARK = 0.82

MOCK_GONDOLAS = [
    {
        "id": "mock-1",
        "pharmacy_code": "14001",
        "gondola_code": "I.16",
        "coverage": 87.5,
        "overall_f1": 0.88,
        "metrics": {"precision": 0.90, "recall": 0.86, "f1": 0.88},
        "top_photo_result_id": "top-p1",
        "bottom_photo_result_id": "bot-p1",
        "top_image_url": "https://images.unsplash.com/photo-1542838132-92c53300491e?auto=format&fit=crop&q=80&w=800",
        "bottom_image_url": "https://images.unsplash.com/photo-1604719312566-8912e9227c6a?auto=format&fit=crop&q=80&w=800",
        "top_created_at": "2026-06-22T10:15:00Z",
        "bottom_created_at": "2026-06-22T10:15:30Z",
        "created_at": "2026-06-22T10:16:00Z",
        "updated_at": "2026-06-22T10:16:00Z",
        "reports": {
            "total_items": 45,
            "detected_skus": 38,
            "mismatches": [
                {"shelf": "Shelf 2", "issue": "Missing item: Paracetamol 500mg", "severity": "high"},
                {"shelf": "Shelf 3", "issue": "Wrong facing count: Ibuprofen (expected 4, found 2)", "severity": "medium"}
            ],
            "compliance_percentage": 87.5
        }
    },
    {
        "id": "mock-2",
        "pharmacy_code": "14001",
        "gondola_code": "I.17",
        "coverage": 95.0,
        "overall_f1": 0.96,
        "metrics": {"precision": 0.97, "recall": 0.93, "f1": 0.96},
        "top_photo_result_id": "top-p2",
        "bottom_photo_result_id": "bot-p2",
        "top_image_url": "https://images.unsplash.com/photo-1578916171728-46686eac8d58?auto=format&fit=crop&q=80&w=800",
        "bottom_image_url": "https://images.unsplash.com/photo-1583258292688-d0213df4a3a8?auto=format&fit=crop&q=80&w=800",
        "top_created_at": "2026-06-22T11:20:00Z",
        "bottom_created_at": "2026-06-22T11:21:00Z",
        "created_at": "2026-06-22T11:22:00Z",
        "updated_at": "2026-06-22T11:22:00Z",
        "reports": {
            "total_items": 60,
            "detected_skus": 58,
            "mismatches": [],
            "compliance_percentage": 95.0
        }
    },
    {
        "id": "mock-3",
        "pharmacy_code": "14002",
        "gondola_code": "A.01",
        "coverage": 71.0,
        "overall_f1": 0.76,
        "metrics": {"precision": 0.80, "recall": 0.72, "f1": 0.76},
        "top_photo_result_id": "top-p3",
        "bottom_photo_result_id": "bot-p3",
        "top_image_url": "https://images.unsplash.com/photo-1604719312566-8912e9227c6a?auto=format&fit=crop&q=80&w=800",
        "bottom_image_url": "https://images.unsplash.com/photo-1542838132-92c53300491e?auto=format&fit=crop&q=80&w=800",
        "top_created_at": "2026-06-22T12:05:00Z",
        "bottom_created_at": "2026-06-22T12:06:00Z",
        "created_at": "2026-06-22T12:07:00Z",
        "updated_at": "2026-06-22T12:07:00Z",
        "reports": {
            "total_items": 32,
            "detected_skus": 23,
            "mismatches": [
                {"shelf": "Shelf 1", "issue": "Incorrect category placement: Cough Syrups on Baby shelf", "severity": "high"},
                {"shelf": "Shelf 4", "issue": "Missing barcode scanner tag", "severity": "low"}
            ],
            "compliance_percentage": 71.0
        }
    },
    {
        "id": "mock-4",
        "pharmacy_code": "14003",
        "gondola_code": "B.04",
        "coverage": 82.0,
        "overall_f1": 0.79,
        "metrics": {"precision": 0.82, "recall": 0.76, "f1": 0.79},
        "top_photo_result_id": "top-p4",
        "bottom_photo_result_id": "bot-p4",
        "top_image_url": "https://images.unsplash.com/photo-1583258292688-d0213df4a3a8?auto=format&fit=crop&q=80&w=800",
        "bottom_image_url": "https://images.unsplash.com/photo-1578916171728-46686eac8d58?auto=format&fit=crop&q=80&w=800",
        "top_created_at": "2026-06-22T13:40:00Z",
        "bottom_created_at": "2026-06-22T13:41:00Z",
        "created_at": "2026-06-22T13:42:00Z",
        "updated_at": "2026-06-22T13:42:00Z",
        "reports": {
            "total_items": 50,
            "detected_skus": 41,
            "mismatches": [
                {"shelf": "Shelf 2", "issue": "Out of Stock: Vitamin C Tablets", "severity": "medium"}
            ],
            "compliance_percentage": 82.0
        }
    }
]

# In-memory store for mock reviews
MOCK_REVIEWS = {
    "14001:I.16": [
        {
            "id": 1,
            "pharmacy_id": "pharm-1",
            "gondola_id": "gond-1",
            "status": "pending",
            "reason": "Initial auto-flagged for low F1 on Shelf 3",
            "reviewed_by": "System Auto-Audit",
            "created_at": "2026-06-22T10:17:00Z"
        }
    ],
    "14002:A.01": [
        {
            "id": 2,
            "pharmacy_id": "pharm-3",
            "gondola_id": "gond-3",
            "status": "rejected",
            "reason": "Plano mismatch verified on Shelf 1. Cough syrups misplaced.",
            "reviewed_by": "admin@plano.ai",
            "created_at": "2026-06-22T12:30:00Z"
        }
    ]
}

# Add helper properties for source images in mock rows
for r in MOCK_GONDOLAS:
    images = []
    if r.get("top_image_url"):
        images.append({
            "section": "TOP_HALF",
            "image_url": r["top_image_url"],
            "created_at": r.get("top_created_at"),
            "photo_result_id": r.get("top_photo_result_id")
        })
    if r.get("bottom_image_url"):
        images.append({
            "section": "BOTTOM_HALF",
            "image_url": r["bottom_image_url"],
            "created_at": r.get("bottom_created_at"),
            "photo_result_id": r.get("bottom_photo_result_id")
        })
    r["source_images"] = images


# --- API REQUEST MODELS ---
class ReviewRequest(BaseModel):
    pharmacy_code: str
    gondola_code: str
    status: str
    reason: str
    reviewed_by: Optional[str] = "admin_dashboard"


if "normalize_review_status" not in globals():
    def normalize_review_status(status: str) -> str:
        value = str(status or "").strip().lower()
        if value == "accepted":
            return "approved"
        if value in {"pending", "approved", "rejected"}:
            return value
        return "pending"


# --- CONTROLLER ROUTERS ---

@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    """Serve the single-page admin dashboard."""
    try:
        if MOCK_MODE:
            # Gather mock dashboard stats
            total_gondolas = len(MOCK_GONDOLAS)
            total_pharmacies = len(set(r["pharmacy_code"] for r in MOCK_GONDOLAS))
            total_images = sum(len(r.get("source_images", [])) for r in MOCK_GONDOLAS)
            rows = MOCK_GONDOLAS
            mock_counts = {}
            for row in MOCK_GONDOLAS:
                code = str(row.get("pharmacy_code") or "")
                mock_counts[code] = mock_counts.get(code, 0) + 1
            gondola_inventory_counts = {
                "total": sum(mock_counts.values()),
                "by_pharmacy": mock_counts,
            }
            benchmark = MOCK_BENCHMARK
        else:
            summary = data_client.fetch_dashboard_summary(limit=500)
            total_gondolas = summary.get("gondola_count", 0)
            total_pharmacies = summary.get("pharmacy_count", 0)
            total_images = summary.get("image_count", 0)
            rows = summary.get("rows", [])
            gondola_inventory_counts = data_client.fetch_gondola_inventory_counts()
            benchmark = data_client.fetch_benchmark()

        # Augment rows with default review status — reviews are loaded lazily
        # via /api/gondola-detail when user clicks a row, avoiding N+1 queries.
        augmented_rows = []
        for row in rows:
            pharm_code = row.get("pharmacy_code")
            gond_code = row.get("gondola_code")
            row_copy = dict(row)

            if MOCK_MODE:
                key = f"{pharm_code}:{gond_code}"
                reviews = MOCK_REVIEWS.get(key, [])
                latest_review = reviews[0] if reviews else None
                row_copy["latest_review_status"] = normalize_review_status(latest_review.get("status")) if latest_review else "pending"
                row_copy["latest_review_reason"] = latest_review.get("reason", "") if latest_review else ""
            else:
                # Skip per-row DB lookup on homepage — avoids hundreds of HTTP calls.
                # Status will be refreshed when user opens gondola detail panel.
                row_copy["latest_review_status"] = "pending"
                row_copy["latest_review_reason"] = ""

            augmented_rows.append(row_copy)

        # Fix for Starlette 0.36+: pass request as first positional arg,
        # context dict must NOT include 'request' (it's injected automatically).
        return templates.TemplateResponse(
            request,
            "index.html",
            {
                "mock_mode": MOCK_MODE,
                "total_gondolas": total_gondolas,
                "total_pharmacies": total_pharmacies,
                "total_images": total_images,
                "rows": augmented_rows,
                "gondola_inventory_counts": gondola_inventory_counts,
                "benchmark": benchmark
            }
        )
    except Exception as e:
        logger.exception("Error serving homepage")
        return HTMLResponse(
            content=f"<h1>Dashboard Server Error</h1><p>{str(e)}</p>",
            status_code=500
        )


@app.get("/api/review-statuses")
async def get_all_review_statuses():
    """Return all latest review statuses keyed by pharmacy_code -> gondola_code.
    Uses 3 DB calls total regardless of gondola count (vs N+1 before).
    """
    if MOCK_MODE:
        result = {}
        for key, reviews in MOCK_REVIEWS.items():
            if reviews:
                pharm, gond = key.split(":", 1)
                result.setdefault(pharm, {})[gond] = {
                    "status": normalize_review_status(reviews[0]["status"]),
                    "reason": reviews[0].get("reason", ""),
                }
        return result
    else:
        try:
            return data_client.fetch_all_latest_review_statuses()
        except Exception as e:
            logger.error(f"Error fetching all review statuses: {e}")
            return {}


@app.get("/api/gondola-detail")
async def get_gondola_detail(
    pharmacy_code: str = Query(..., description="Pharmacy unique code identifier"),
    gondola_code: str = Query(..., description="Gondola slot code location")
):
    """Fetch full detailed results, report metrics, and review audit history."""
    try:
        # 1. Fetch main detail record
        if MOCK_MODE:
            matched = [
                r for r in MOCK_GONDOLAS 
                if r["pharmacy_code"] == pharmacy_code and r["gondola_code"] == gondola_code
            ]
            detail = matched[0] if matched else None
        else:
            detail = data_client.fetch_gondola_detail(pharmacy_code, gondola_code)

        if not detail:
            raise HTTPException(status_code=404, detail="Gondola result record not found.")

        # 2. Fetch Review logs history
        if MOCK_MODE:
            key = f"{pharmacy_code}:{gondola_code}"
            reviews = MOCK_REVIEWS.get(key, [])
        else:
            try:
                reviews = data_client.fetch_review_history(pharmacy_code, gondola_code)
            except Exception as e:
                logger.error(f"Failed to fetch review history: {e}")
                reviews = []

        # Return consolidated detailed response
        return {
            "detail": detail,
            "reviews": reviews
        }
    except HTTPException as he:
        raise he
    except Exception as e:
        logger.error(f"Error serving gondola details API: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/audit", response_class=HTMLResponse)
async def audit_page(
    request: Request,
    pharmacy_code: str = Query(..., description="Pharmacy unique code identifier"),
    gondola_code: str = Query(..., description="Gondola slot code location")
):
    """Render a full-page audit workspace for one gondola."""
    try:
        if MOCK_MODE:
            matched = [
                r for r in MOCK_GONDOLAS
                if r["pharmacy_code"] == pharmacy_code and r["gondola_code"] == gondola_code
            ]
            detail = matched[0] if matched else None
            reviews = MOCK_REVIEWS.get(f"{pharmacy_code}:{gondola_code}", [])
            planograms = []
            benchmark = MOCK_BENCHMARK
        else:
            detail = data_client.fetch_gondola_detail(pharmacy_code, gondola_code)
            reviews = data_client.fetch_review_history(pharmacy_code, gondola_code)
            planograms = data_client.fetch_planogram_drafts(gondola_code)
            benchmark = data_client.fetch_benchmark()

        if not detail:
            raise HTTPException(status_code=404, detail="Gondola result record not found.")

        return templates.TemplateResponse(
            request,
            "audit.html",
            {
                "mock_mode": MOCK_MODE,
                "detail": detail,
                "reviews": reviews,
                "planograms": planograms,
                "benchmark": benchmark,
            }
        )
    except HTTPException as he:
        raise he
    except Exception as e:
        logger.exception("Error serving audit page")
        return HTMLResponse(
            content=f"<h1>Audit Page Error</h1><p>{str(e)}</p>",
            status_code=500
        )


@app.post("/api/save-review")
async def save_gondola_review(req: ReviewRequest):
    """Submit a manual review classification audit report."""
    try:
        raw_status = req.status.strip().lower()
        if raw_status not in {"pending", "approved", "accepted", "rejected"}:
            raise HTTPException(status_code=400, detail="Review status must be 'pending', 'approved', or 'rejected'.")
        status_clean = normalize_review_status(raw_status)

        if MOCK_MODE:
            key = f"{req.pharmacy_code}:{req.gondola_code}"
            
            # Find matching mock IDs (simulate db layer)
            matched_gondolas = [
                g for g in MOCK_GONDOLAS 
                if g["pharmacy_code"] == req.pharmacy_code and g["gondola_code"] == req.gondola_code
            ]
            if not matched_gondolas:
                raise HTTPException(status_code=404, detail="Pharmacy/Gondola pair not found.")
            
            new_review = {
                "id": len(MOCK_REVIEWS.get(key, [])) + 1,
                "pharmacy_id": "pharm-id-mock",
                "gondola_id": matched_gondolas[0]["id"],
                "status": status_clean,
                "reason": req.reason,
                "reviewed_by": req.reviewed_by or "admin_dashboard",
                "created_at": "2026-06-22T15:24:00Z" # Fixed mock time
            }
            if key not in MOCK_REVIEWS:
                MOCK_REVIEWS[key] = []
            MOCK_REVIEWS[key].insert(0, new_review)
            saved_record = new_review
        else:
            saved_record = data_client.save_review(
                pharmacy_code=req.pharmacy_code,
                gondola_code=req.gondola_code,
                status=status_clean,
                reason=req.reason,
                reviewed_by=req.reviewed_by
            )

        return {
            "success": True,
            "saved_review": saved_record
        }
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        logger.error(f"Error saving review audit: {e}")
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=True)
