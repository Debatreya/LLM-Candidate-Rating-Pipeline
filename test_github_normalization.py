#!/usr/bin/env python3

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'saac_pipeline'))

from saac_pipeline.utils import normalize_github_url

# Test GitHub URLs from the CSV
test_urls = [
    "https://github.com/yashika1221",  # Yashika's URL
    "Soumil221",  # Soumil's URL - should be normalized
    "https://github.com/ArnavSharma005",  # Arnav's URL
]

print("Testing GitHub URL normalization:")
for url in test_urls:
    normalized = normalize_github_url(url)
    print(f"  {url} -> {normalized}")
