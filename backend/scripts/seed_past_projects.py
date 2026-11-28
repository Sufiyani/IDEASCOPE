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
from app.models import Base, Category, PastProject, PastProjectFeature


def load_json_file(filepath: str):
    """Load data from JSON file"""
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)


def seed_categories(db: Session):
    """Seed categories into database"""
    print("🔄 Seeding categories...")
    
    categories_path = Path(__file__).parent / "seed_data" / "categories.json"
    categories_data = load_json_file(str(categories_path))
    
    for cat_data in categories_data:
        # Check if category already exists
        existing = db.query(Category).filter(Category.id == cat_data['id']).first()
        if not existing:
            category = Category(
                id=cat_data['id'],
                name=cat_data['name'],
                description=cat_data['description']
            )
            db.add(category)
            print(f"  ✅ Added category: {cat_data['name']}")
        else:
            print(f"  ⏭️  Category already exists: {cat_data['name']}")
    
    db.commit()
    print("✅ Categories seeded successfully!\n")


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
            # Create past project
            project = PastProject(
                title=proj_data['title'],
                abstract=proj_data['abstract'],
                supervisor=proj_data['supervisor'],
                year=proj_data['year'],
                batch=proj_data['batch'],
                category_id=proj_data['category_id'],
                sdgs=proj_data['sdgs'],
                group_members=proj_data['group_members']
            )
            db.add(project)
            db.flush()  # Get project ID
            
            # Add features
            for feature_name in proj_data.get('features', []):
                feature = PastProjectFeature(
                    past_project_id=project.id,
                    feature_name=feature_name
                )
                db.add(feature)
            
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
        total_features = db.query(PastProjectFeature).count()
        
        print("=" * 60)
        print("📊 SEEDING COMPLETED SUCCESSFULLY!")
        print("=" * 60)
        print(f"  📁 Total Categories: {total_categories}")
        print(f"  📝 Total Projects: {total_projects}")
        print(f"  ⚙️  Total Features: {total_features}")
        print("=" * 60)
        
    except Exception as e:
        print(f"❌ Error during seeding: {e}")
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
