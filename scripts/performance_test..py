#!/usr/bin/env python
"""
Performance testing script for AR Invoicing API.
Measures response times for key operations.
"""

import sys
import os
import time
import json
import statistics
import requests
from datetime import datetime
from typing import List, Dict, Any
from concurrent.futures import ThreadPoolExecutor

sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

BASE_URL = "http://localhost:8000"
TENANT_ID = "default_tenant"


class PerformanceTest:
    def __init__(self):
        self.results = {
            "create_invoice": [],
            "get_invoice": [],
            "approve_invoice": [],
            "record_payment": [],
        }

    def run_test(self, test_name: str, func, iterations: int = 10) -> List[float]:
        """Run a test function multiple times and record durations"""

        durations = []

        for i in range(iterations):
            start_time = time.time()
            try:
                result = func()
                duration = time.time() - start_time
                durations.append(duration)
                print(f"   ✓ {test_name} iteration {i + 1}: {duration:.3f}s")
            except Exception as e:
                print(f"   ✗ {test_name} iteration {i + 1} failed: {str(e)}")

        return durations

    def test_create_invoice(self) -> Dict[str, Any]:
        """Test invoice creation performance"""

        def create_invoice():
            payload = {
                "tenant_id": TENANT_ID,
                "entity_id": TENANT_ID,
                "customer_id": "test-customer-id",  # Would need valid ID
                "invoice_date": datetime.now().isoformat(),}