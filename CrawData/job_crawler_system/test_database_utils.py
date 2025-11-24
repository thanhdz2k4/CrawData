#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Comprehensive test for database utils module

Test scenarios:
1. Hash calculation consistency
2. Insert new job posting
3. Update existing job with changed content (versioning)
4. Update existing job with unchanged content
5. Mark job as inactive
6. Get statistics
"""

import sys
import os
from pathlib import Path

# Add project directory to Python path
project_dir = Path(__file__).parent.absolute()
if str(project_dir) not in sys.path:
    sys.path.insert(0, str(project_dir))

from datetime import datetime
from config import setup_logging, get_collection
from src.utils.database import (
    calculate_content_hash,
    MongoDBHelper,
    create_helper
)

# def cleanup_test_data(helper: MongoDBHelper):
#     """Xóa test data"""
#     helper.raw_collection.delete_many({'source': 'test'})
#     helper.history_collection.delete_many({'source': 'test'})
#     print("   ✓ Cleaned up test data")

def test_hash_calculation():
    """Test 1: Hash calculation"""
    print("\n1. Testing hash calculation...")
    
    data1 = {
        'title': 'Senior Python Developer',
        'company': 'Tech Corp',
        'salary_raw': '2000-3000 USD'
    }
    
    data2 = {
        'title': 'Senior Python Developer',
        'company': 'Tech Corp',
        'salary_raw': '2000-3000 USD'
    }
    
    data3 = {
        'title': 'Junior Python Developer',  # Khác title
        'company': 'Tech Corp',
        'salary_raw': '2000-3000 USD'
    }
    
    hash1 = calculate_content_hash(data1)
    hash2 = calculate_content_hash(data2)
    hash3 = calculate_content_hash(data3)
    
    print(f"   Hash 1: {hash1[:16]}...")
    print(f"   Hash 2: {hash2[:16]}...")
    print(f"   Hash 3: {hash3[:16]}...")
    
    assert hash1 == hash2, "Same data should produce same hash"
    assert hash1 != hash3, "Different data should produce different hash"
    
    print("   ✓ Hash calculation works correctly")
    return True

def test_insert_new_job(helper: MongoDBHelper):
    """Test 2: Insert new job posting"""
    print("\n2. Testing insert new job...")
    
    job_item = {
        'url': 'https://test.com/job/1',
        'source': 'test',
        'raw_data': {
            'title': 'Python Developer',
            'company': 'Test Corp',
            'salary_raw': '1000-2000 USD',
            'description': 'We are looking for...',
            'requirements': 'Python, Django'
        }
    }
    
    is_new, doc_id, status = helper.upsert_job(job_item)
    
    print(f"   Result: is_new={is_new}, doc_id={doc_id}, status={status}")
    
    assert is_new == True, "Should be a new document"
    assert status == 'inserted', "Status should be 'inserted'"
    assert doc_id is not None, "Should have document ID"
    
    # Verify document in database
    doc = helper.get_job('https://test.com/job/1', 'test')
    assert doc is not None, "Document should exist"
    assert doc['metadata']['version'] == 1, "Version should be 1"
    assert doc['metadata']['is_active'] == True, "Should be active"
    
    print("   ✓ New job inserted successfully")
    print(f"   ✓ Version: {doc['metadata']['version']}")
    print(f"   ✓ Content hash: {doc['content_hash'][:16]}...")
    
    return doc

def test_update_changed_content(helper: MongoDBHelper, original_doc):
    """Test 3: Update with changed content (should create new version)"""
    print("\n3. Testing update with changed content...")
    
    # Same URL but different content
    updated_job = {
        'url': 'https://test.com/job/1',
        'source': 'test',
        'raw_data': {
            'title': 'Senior Python Developer',  # Changed!
            'company': 'Test Corp',
            'salary_raw': '2000-3000 USD',  # Changed!
            'description': 'We are looking for senior...',  # Changed!
            'requirements': 'Python, Django, AWS'  # Changed!
        }
    }
    
    is_new, doc_id, status = helper.upsert_job(updated_job)
    
    print(f"   Result: is_new={is_new}, doc_id={doc_id}, status={status}")
    
    assert is_new == False, "Should not be new"
    assert status == 'updated', "Status should be 'updated'"
    
    # Verify version increased
    doc = helper.get_job('https://test.com/job/1', 'test')
    assert doc['metadata']['version'] == 2, "Version should increase to 2"
    assert doc['raw_data']['title'] == 'Senior Python Developer', "Title should be updated"
    
    # Verify history
    history_count = helper.history_collection.count_documents({'source': 'test'})
    assert history_count == 1, "Should have 1 history record"
    
    print("   ✓ Content updated successfully")
    print(f"   ✓ Version: {original_doc['metadata']['version']} -> {doc['metadata']['version']}")
    print(f"   ✓ History records: {history_count}")
    
    return doc

def test_update_unchanged_content(helper: MongoDBHelper):
    """Test 4: Update with unchanged content (should only update timestamp)"""
    print("\n4. Testing update with unchanged content...")
    
    # Same content as test 3
    same_job = {
        'url': 'https://test.com/job/1',
        'source': 'test',
        'raw_data': {
            'title': 'Senior Python Developer',
            'company': 'Test Corp',
            'salary_raw': '2000-3000 USD',
            'description': 'We are looking for senior...',
            'requirements': 'Python, Django, AWS'
        }
    }
    
    doc_before = helper.get_job('https://test.com/job/1', 'test')
    
    is_new, doc_id, status = helper.upsert_job(same_job)
    
    print(f"   Result: is_new={is_new}, doc_id={doc_id}, status={status}")
    
    assert is_new == False, "Should not be new"
    assert status == 'unchanged', "Status should be 'unchanged'"
    
    # Verify version NOT increased
    doc_after = helper.get_job('https://test.com/job/1', 'test')
    assert doc_after['metadata']['version'] == doc_before['metadata']['version'], "Version should not change"
    
    # Verify timestamp updated
    assert doc_after['last_seen_timestamp'] > doc_before['last_seen_timestamp'], "Timestamp should be updated"
    
    print("   ✓ Content unchanged, only timestamp updated")
    print(f"   ✓ Version remained: {doc_after['metadata']['version']}")
    
    return True

def test_mark_inactive(helper: MongoDBHelper):
    """Test 5: Mark job as inactive"""
    print("\n5. Testing mark as inactive...")
    
    success = helper.mark_as_inactive('https://test.com/job/1', 'test')
    
    assert success == True, "Should successfully mark as inactive"
    
    doc = helper.get_job('https://test.com/job/1', 'test')
    assert doc['metadata']['is_active'] == False, "Should be inactive"
    assert 'deactivated_at' in doc['metadata'], "Should have deactivated_at timestamp"
    
    print("   ✓ Job marked as inactive")
    print(f"   ✓ Deactivated at: {doc['metadata']['deactivated_at']}")
    
    return True

def test_statistics(helper: MongoDBHelper):
    """Test 6: Get statistics"""
    print("\n6. Testing statistics...")
    
    stats = helper.get_statistics(source='test')
    
    print(f"   Statistics: {stats}")
    
    assert stats['total_jobs'] == 1, "Should have 1 total job"
    assert stats['active_jobs'] == 0, "Should have 0 active jobs (marked inactive)"
    assert stats['inactive_jobs'] == 1, "Should have 1 inactive job"
    assert stats['max_version'] == 2, "Max version should be 2"
    
    print("   ✓ Statistics correct")
    
    return stats

def main():
    print("=" * 60)
    print("Testing Database Utils - Document Versioning")
    print("=" * 60)
    
    # Setup
    setup_logging()
    helper = create_helper()
    
    # Clean up any existing test data
    # cleanup_test_data(helper)
    
    try:
        # Run tests
        test_hash_calculation()
        
        doc1 = test_insert_new_job(helper)
        doc2 = test_update_changed_content(helper, doc1)
        test_update_unchanged_content(helper)
        test_mark_inactive(helper)
        stats = test_statistics(helper)
        
        # Summary
        print("\n" + "=" * 60)
        print("✓ ALL TESTS PASSED!")
        print("=" * 60)
        print("\nTest Summary:")
        print(f"  1. ✓ Hash calculation works")
        print(f"  2. ✓ New job insertion")
        print(f"  3. ✓ Content update with versioning")
        print(f"  4. ✓ Unchanged content handling")
        print(f"  5. ✓ Mark as inactive")
        print(f"  6. ✓ Statistics retrieval")
        print("\nFinal Statistics:")
        print(f"  - Total jobs: {stats['total_jobs']}")
        print(f"  - Active: {stats['active_jobs']}")
        print(f"  - Inactive: {stats['inactive_jobs']}")
        print(f"  - Max version: {stats['max_version']}")
        print(f"  - Avg version: {stats['avg_version']}")
        print("\n✓ Document versioning system working perfectly! 🎉")
        print("=" * 60)
        
        # Cleanup
        #cleanup_test_data(helper)
        
        return True
        
    except AssertionError as e:
        print(f"\n✗ Test failed: {e}")
        #cleanup_test_data(helper)
        return False
    except Exception as e:
        print(f"\n✗ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        #cleanup_test_data(helper)
        return False

if __name__ == "__main__":
    import sys
    success = main()
    sys.exit(0 if success else 1)
