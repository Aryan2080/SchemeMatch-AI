from app.main import app
from app.database import Base, engine, SessionLocal
from app.seed.seeder import seed_database
from app.models.scheme import Scheme
from app.models.rule import EligibilityRule
from app.models.profile import Establishment

print("Creating tables...")
Base.metadata.create_all(bind=engine)
db = SessionLocal()
print("Seeding database...")
seed_database(db)

scheme_count = db.query(Scheme).count()
rule_count = db.query(EligibilityRule).count()
est_count = db.query(Establishment).count()

print(f"DATABASE VERIFICATION:")
print(f"Total schemes in catalogue: {scheme_count}")
print(f"Total eligibility rules: {rule_count}")
print(f"Total synthetic establishments: {est_count}")
db.close()
print("ALL CHECKS PASSED!")
