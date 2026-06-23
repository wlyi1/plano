import os
import sys
import traceback
from dotenv import load_dotenv

# Ensure we can import dashboard_data
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

try:
    from dashboard_data import SupabaseDashboardData
    
    print("Initializing SupabaseDashboardData...")
    data = SupabaseDashboardData()
    print("Successfully initialized!")
    
    print("\n--- Inspecting Table Columns ---")
    try:
        res = data.client.table(data.gondola_result_table).select("*").limit(1).execute()
        if res.data:
            print("Columns in table:", list(res.data[0].keys()))
        else:
            print("Table is empty, cannot inspect columns.")
    except Exception as e:
        print("ERROR inspecting table columns:")
        traceback.print_exc()

        
    print("\n2. Testing fetch_dashboard_summary()...")
    try:
        summary = data.fetch_dashboard_summary(limit=10)
        print(f"Gondola count: {summary.get('gondola_count')}")
        print(f"Pharmacy count: {summary.get('pharmacy_count')}")
        print(f"Image count: {summary.get('image_count')}")
        rows = summary.get("rows", [])
        print(f"Fetched {len(rows)} rows.")
        
        if rows:
            first_row = rows[0]
            print(f"First row: pharmacy_code={first_row.get('pharmacy_code')}, gondola_code={first_row.get('gondola_code')}")
            
            print("\n3. Testing fetch_latest_review() on first row...")
            try:
                latest_review = data.fetch_latest_review(first_row.get('pharmacy_code'), first_row.get('gondola_code'))
                print(f"Latest review: {latest_review}")
            except Exception as e:
                print("ERROR in fetch_latest_review():")
                traceback.print_exc()
    except Exception as e:
        print("ERROR in fetch_dashboard_summary():")
        traceback.print_exc()

except Exception as e:
    print("Initialization failed:")
    traceback.print_exc()
