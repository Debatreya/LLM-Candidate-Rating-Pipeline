#!/usr/bin/env python3

import pandas as pd
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'saac_pipeline'))

from saac_pipeline.core.processors.candidate_parser import CandidateParser

# Load and parse the CSV
parser = CandidateParser()
df = pd.read_csv("Input/SAAC.csv")

print("Raw CSV GitHub URLs:")
github_col = None
for col in df.columns:
    if 'github' in col.lower():
        github_col = col
        break

if github_col:
    print(f"Column: {github_col}")
    for idx, url in enumerate(df[github_col]):
        print(f"  Row {idx}: '{url}' (type: {type(url)})")

print("\nParsing candidates...")
candidates = parser.parse_candidates(df)

print(f"\nParsed {len(candidates)} candidates:")
for candidate in candidates:
    print(f"  {candidate.full_name} ({candidate.roll_number})")
    print(f"    GitHub URL: '{candidate.github_url}' (type: {type(candidate.github_url)})")
    print(f"    Is None/Empty?: {candidate.github_url is None or candidate.github_url == ''}")
