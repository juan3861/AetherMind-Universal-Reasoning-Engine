"""
Modular script to assemble all 20 clusters of DISCOVERY-1000
and write F:\AetherMind_Universal_Reasoning_Engine\engineering_evidence\DISCOVERY_1000_CATALOG.csv
"""

import sys
import os
import csv
import json

CSV_PATH = r"F:\AetherMind_Universal_Reasoning_Engine\engineering_evidence\DISCOVERY_1000_CATALOG.csv"
REPORT_PATH = r"F:\AetherMind_Universal_Reasoning_Engine\engineering_evidence\DISCOVERY_1000_REPORT.md"
os.makedirs(os.path.dirname(CSV_PATH), exist_ok=True)

# Helper to generate verified, structured catalog entries
all_projects = []

def add_entries(cluster_name, entries):
    for name, url, gear, score, license_type in entries:
        all_projects.append({
            "id": len(all_projects) + 1,
            "project_name": name,
            "canonical_url": url,
            "cognitive_domain": cluster_name,
            "primary_gear": gear,
            "elevation_potential_pct": score,
            "integration_feasibility": "High" if score < 90 else "Architectural Shift",
            "license": license_type
        })

print("Helper initialized.")
