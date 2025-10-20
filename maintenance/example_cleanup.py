#!/usr/bin/env python3
"""
Example script demonstrating cleanup functionality usage.

This script shows how to use the DataCleanupManager programmatically
and can be adapted for scheduled maintenance tasks.
"""

import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.append(str(Path(__file__).parent.parent))

from maintenance.cleanup import DataCleanupManager


def main():
    """Example cleanup workflow"""
    print("🧹 Meta Ad Scraper - Maintenance Example")
    print("=" * 50)
    
    # Initialize cleanup manager
    cleanup_manager = DataCleanupManager()
    
    # 1. Get recommendations
    print("\n📊 Getting cleanup recommendations...")
    recommendations = cleanup_manager.get_cleanup_recommendations()
    
    if recommendations.get('actions'):
        print(f"📈 Potential space savings: {recommendations['potential_savings_mb']:.2f} MB")
        
        for action in recommendations['actions']:
            print(f"   • {action['description']} ({action['estimated_savings_mb']:.2f} MB)")
    else:
        print("✅ No cleanup actions recommended at this time")
    
    # 2. Database maintenance (always safe to run)
    print("\n🔧 Optimizing database...")
    vacuum_stats = cleanup_manager.vacuum_database()
    
    if vacuum_stats['success']:
        print("✅ Database optimized successfully")
        for operation in vacuum_stats['operations']:
            print(f"   • {operation}")
        if 'database_size_mb' in vacuum_stats:
            print(f"   • Database size: {vacuum_stats['database_size_mb']} MB")
    else:
        print(f"❌ Database optimization failed: {vacuum_stats.get('error')}")
    
    # 3. Check for orphaned files (dry run)
    print("\n🗂️  Checking for orphaned files...")
    file_stats = cleanup_manager.cleanup_orphaned_files(dry_run=True)
    
    if file_stats['files_deleted'] > 0:
        print(f"⚠️  Found {file_stats['files_deleted']} orphaned files")
        print(f"   • Potential space savings: {file_stats['space_freed_mb']:.2f} MB")
        print("   • Run 'python maintenance/cleanup.py files' to clean them up")
    else:
        print("✅ No orphaned files found")
    
    # 4. Check for old jobs (dry run - 90 days retention)
    print("\n📅 Checking for old jobs (90+ days)...")
    job_stats = cleanup_manager.cleanup_old_jobs(retention_days=90, dry_run=True)
    
    if job_stats['jobs_deleted'] > 0:
        print(f"⚠️  Found {job_stats['jobs_deleted']} old jobs")
        print(f"   • Potential space savings: {job_stats['space_freed_mb']:.2f} MB")
        print("   • Run 'python maintenance/cleanup.py jobs --retention-days 90' to clean them up")
    else:
        print("✅ No old jobs found")
    
    print("\n" + "=" * 50)
    print("🏁 Maintenance check complete!")
    
    # Summary
    total_potential = (
        recommendations.get('potential_savings_mb', 0) +
        file_stats.get('space_freed_mb', 0) +
        job_stats.get('space_freed_mb', 0)
    )
    
    if total_potential > 0:
        print(f"💾 Total potential space savings: {total_potential:.2f} MB")
        print("\n💡 Run cleanup commands with --dry-run first to preview changes")
    else:
        print("✅ System is well-maintained - no cleanup needed")


if __name__ == '__main__':
    main()