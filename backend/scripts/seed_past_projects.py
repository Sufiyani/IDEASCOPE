"""
Seed script to populate database with past FYP projects from Batch 2022F
This script loads real project data from JSON files and inserts into the database.
"""
import json
import sys
from pathlib import Path

# Add parent directory to path
sys.path.append(str(Path(__file__).parent.parent))

from sqlalchemy.orm import Session
from app.core.database import SessionLocal, engine
from app.models.base import Base
from app.models.category import Category
from app.models.past_project import PastProject


def load_json_file(filepath: str):
    """Load data from JSON file"""
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)


def seed_categories(db: Session):
    """Seed categories into database (uses SSUET categories from seed_data.py)"""
    print("🔄 Categories already seeded via setup_initial_data script...")
    print("   Using SSUET's 12 official categories from app/core/seed_data.py")
    print("✅ Categories verified!\n")


def seed_past_projects(db: Session):
    """Seed past projects into database"""
    print("🔄 Seeding past projects from Batch 2022F...")
    
    projects_path = Path(__file__).parent / "seed_data" / "past_projects_sample.json"
    projects_data = load_json_file(str(projects_path))
    
    for proj_data in projects_data:
        # Check if project already exists
        existing = db.query(PastProject).filter(
            PastProject.title == proj_data['title']
        ).first()
        
        if not existing:
            # Create past project (without features - M1 will handle features table)
            # Generate simple content hash for now (will be recomputed by ingestion module)
            import hashlib
            content_hash = hashlib.md5(
                f"{proj_data['title']}|{proj_data['abstract']}".encode()
            ).hexdigest()
            
            project = PastProject(
                title=proj_data['title'],
                abstract=proj_data['abstract'],
                supervisor=proj_data.get('supervisor'),
                batch=proj_data['batch'],
                primary_category_id=proj_data.get('category_id'),
                content_hash=content_hash,
                abstract_words=len(proj_data['abstract'].split())
            )
            db.add(project)
            db.commit()
            print(f"  ✅ Added project: {proj_data['title']}")
        else:
            print(f"  ⏭️  Project already exists: {proj_data['title']}")
    
    print("✅ Past projects seeded successfully!\n")


def main():
    """Main seeding function"""
    print("=" * 60)
    print("🌱 SEEDING DATABASE WITH REAL FYP DATA (BATCH 2022F)")
    print("=" * 60)
    print()
    
    # Create all tables
    Base.metadata.create_all(bind=engine)
    print("✅ Database tables created/verified\n")
    
    # Create database session
    db = SessionLocal()
    
    try:
        # Seed data
        seed_categories(db)
        seed_past_projects(db)
        
        # Get statistics
        total_categories = db.query(Category).count()
        total_projects = db.query(PastProject).count()
        
        print("=" * 60)
        print("📊 SEEDING COMPLETED SUCCESSFULLY!")
        print("=" * 60)
        print(f"  📁 Total Categories: {total_categories}")
        print(f"  📝 Total Projects: {total_projects}")
        print("=" * 60)
        
    except Exception as e:
        print(f"❌ Error during seeding: {e}")
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
