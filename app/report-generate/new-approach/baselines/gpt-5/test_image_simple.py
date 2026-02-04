#!/usr/bin/env python3
"""
Simple test to verify image encoding and API call format.
"""

import sys
import os
sys.path.append(os.path.dirname(__file__))

from test_gpt5_baseline import GPT5Baseline

def test_image_detection():
    """Test image path detection."""
    baseline = GPT5Baseline(model="gpt-4o")
    
    # Test prompt with image path
    test_prompt = """
    This is a test task.
    Please analyze the image: `../../../../experiments/user_provided_data/ar_tasks/ar_9.png`
    Generate a simple report.
    """
    
    # Test image path detection
    image_paths = baseline._extract_image_paths_from_prompt(test_prompt)
    print(f"Detected image paths: {image_paths}")
    
    # Test image encoding
    if image_paths:
        encoded = baseline._encode_image_to_base64(image_paths[0])
        if encoded:
            print(f"Image encoded successfully: {len(encoded)} characters")
            print(f"Encoding preview: {encoded[:100]}...")
        else:
            print("Image encoding failed")
    
    return image_paths

if __name__ == "__main__":
    test_image_detection()
