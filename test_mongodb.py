"""
Test MongoDB connection
Run this separately to verify MongoDB is working
"""

from database.mongodb import db

print("="*50)
print("Testing MongoDB Connection")
print("="*50)

if db.connect():
    print("\n✅ MongoDB is connected!")
    
    # Get stats
    stats = db.get_statistics()
    print(f"\n📊 Statistics:")
    print(f"   - Total Patients: {stats['total_patients']}")
    print(f"   - Total EHR: {stats['total_ehr']}")
    print(f"   - Active Outbreaks: {stats['active_outbreaks']}")
    
    # List patients
    patients = db.get_all_patients(5)
    print(f"\n👥 Recent Patients:")
    for p in patients:
        print(f"   - {p['name']} ({p['patient_id']})")
else:
    print("\n❌ MongoDB connection failed!")
    print("   Make sure MongoDB is running:")
    print("   net start MongoDB")

print("\n" + "="*50)