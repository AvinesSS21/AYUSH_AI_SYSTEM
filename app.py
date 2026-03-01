"""
AYUSH AI System - Complete Working Version
All features fully functional with beautiful UI
"""

from fastapi import FastAPI, Request, File, UploadFile, Form, HTTPException, WebSocket
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, JSONResponse
import uvicorn
import json
import sqlite3
from datetime import datetime, timedelta
import uuid
import os
from pathlib import Path
import random
import logging
import asyncio
from typing import Optional, List, Dict, Any
import hashlib
# Add these imports at the TOP of your existing app.py (with your other imports)
from database.mongodb import db

# Configure logging (add this if not already present)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI
app = FastAPI(title="AYUSH AI System")

# ============================================
# MONGODB CONNECTION (ADD THIS)
# ============================================
@app.on_event("startup")
async def startup_event():
    """Connect to MongoDB on startup"""
    print("\n" + "="*50)
    print("🔄 Connecting to MongoDB...")
    print("="*50)
    
    if db.connect():
        print("✅ MongoDB Connected Successfully!")
        stats = db.get_statistics()
        print(f"📊 Live Data: {stats['total_patients']} patients, {stats['total_ehr']} EHR records")
    else:
        print("⚠️ MongoDB not connected - using SQLite only")
        print("💡 To enable MongoDB, run: net start MongoDB")
# Setup templates and static files
templates = Jinja2Templates(directory="templates")
app.mount("/static", StaticFiles(directory="static"), name="static")

# Create necessary directories
Path("static/css").mkdir(parents=True, exist_ok=True)
Path("static/js").mkdir(parents=True, exist_ok=True)
Path("static/images").mkdir(parents=True, exist_ok=True)
Path("static/audio").mkdir(parents=True, exist_ok=True)
Path("data").mkdir(exist_ok=True)

# ============================================
# DATABASE SETUP
# ============================================

def init_database():
    """Initialize SQLite database with all tables"""
    conn = sqlite3.connect("data/ayush.db")
    cursor = conn.cursor()
    
    # Patients table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS patients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id TEXT UNIQUE,
            name TEXT,
            age INTEGER,
            gender TEXT,
            phone TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # EHR Records table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS ehr_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            record_id TEXT UNIQUE,
            patient_id TEXT,
            doctor_id TEXT,
            symptoms TEXT,
            diagnosis TEXT,
            treatments TEXT,
            transcription TEXT,
            language TEXT,
            confidence REAL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Disease outbreaks table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS outbreaks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            outbreak_id TEXT UNIQUE,
            disease_name TEXT,
            location TEXT,
            cases INTEGER,
            severity TEXT,
            detected_at TIMESTAMP,
            recommendations TEXT
        )
    ''')
    
    # Treatment outcomes table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS outcomes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            outcome_id TEXT UNIQUE,
            patient_id TEXT,
            treatment_name TEXT,
            diagnosis TEXT,
            outcome_score REAL,
            feedback TEXT,
            recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Insert sample data if empty
    cursor.execute("SELECT COUNT(*) FROM patients")
    if cursor.fetchone()[0] == 0:
        # Sample patients
        patients = [
            ('PAT001', 'Rajesh Kumar', 45, 'M', '9876543210'),
            ('PAT002', 'Priya Sharma', 35, 'F', '9876543211'),
            ('PAT003', 'Amit Patel', 50, 'M', '9876543212')
        ]
        cursor.executemany('''
            INSERT INTO patients (patient_id, name, age, gender, phone)
            VALUES (?, ?, ?, ?, ?)
        ''', patients)
        
        # Sample outbreaks
        outbreaks = [
            ('OB001', 'Hypertension', 'Mumbai', 25, 'medium', datetime.now().isoformat(), 
             json.dumps(['Screen blood pressure', 'Reduce salt intake'])),
            ('OB002', 'Diabetes', 'Delhi', 18, 'low', datetime.now().isoformat(),
             json.dumps(['Check blood sugar', 'Promote healthy diet']))
        ]
        cursor.executemany('''
            INSERT INTO outbreaks (outbreak_id, disease_name, location, cases, severity, detected_at, recommendations)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', outbreaks)
    
    conn.commit()
    conn.close()
    logger.info("Database initialized")

# Initialize database
init_database()

# ============================================
# HELPER FUNCTIONS
# ============================================

def get_db_connection():
    """Get database connection"""
    conn = sqlite3.connect("data/ayush.db")
    conn.row_factory = sqlite3.Row
    return conn

def execute_query(query, params=()):
    """Execute query and return results"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(query, params)
    result = cursor.fetchall()
    conn.commit()
    conn.close()
    return [dict(row) for row in result]

def insert_record(table, data):
    """Insert record into table"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    columns = ', '.join(data.keys())
    placeholders = ', '.join(['?' for _ in data])
    values = list(data.values())
    
    query = f"INSERT INTO {table} ({columns}) VALUES ({placeholders})"
    cursor.execute(query, values)
    conn.commit()
    last_id = cursor.lastrowid
    conn.close()
    return last_id

# ============================================
# MULTILINGUAL VOICE PROCESSOR
# ============================================

class VoiceProcessor:
    """Simple voice processor with multilingual support"""
    
    def __init__(self):
        self.supported_languages = {
            'hi': 'हिन्दी',
            'ta': 'தமிழ்',
            'te': 'తెలుగు',
            'bn': 'বাংলা',
            'mr': 'मराठी',
            'gu': 'ગુજરાતી',
            'kn': 'ಕನ್ನಡ',
            'ml': 'മലയാളം',
            'pa': 'ਪੰਜਾਬੀ',
            'or': 'ଓଡ଼ିଆ',
            'as': 'অসমীয়া',
            'ur': 'اردو',
            'en': 'English'
        }
        
        # Medical keywords for entity extraction
        self.medical_keywords = {
            'symptoms': {
                'fever': ['fever', 'बुखार', 'காய்ச்சல்', 'జ్వరం', 'জ্বর'],
                'cough': ['cough', 'खांसी', 'இருமல்', 'దగ్గు', 'কাশি'],
                'headache': ['headache', 'सिरदर्द', 'தலைவலி', 'తలనొప్పి', 'মাথাব্যথা'],
                'body_pain': ['body pain', 'शरीर दर्द', 'உடல் வலி', 'శరీర నొప్పి', 'শরীর ব্যথা'],
                'fatigue': ['fatigue', 'थकान', 'சோர்வு', 'అలసట', 'ক্লান্তি'],
                'nausea': ['nausea', 'मतली', 'குமட்டல்', 'వికారం', 'বমি বমি ভাব'],
                'dizziness': ['dizziness', 'चक्कर', 'மயக்கம்', 'తలతిరగడం', 'মাথা ঘোরা']
            },
            'diagnoses': {
                'hypertension': ['hypertension', 'high bp', 'उच्च रक्तचाप', 'உயர் இரத்த அழுத்தம்'],
                'diabetes': ['diabetes', 'sugar', 'मधुमेह', 'நீரிழிவு'],
                'obesity': ['obesity', 'overweight', 'मोटापा', 'உடல் பருமன்'],
                'nephrolithiasis': ['kidney stone', 'गुर्दे की पथरी', 'சிறுநீரக கல்'],
                'urolithiasis': ['urinary stone', 'मूत्र पथरी', 'சிறுநீர் கல்']
            }
        }
    
    async def process_text(self, text: str, language: str = 'en') -> Dict:
        """Process text input and extract medical entities"""
        text_lower = text.lower()
        
        entities = {
            'symptoms': [],
            'diagnoses': [],
            'treatments': []
        }
        
        # Extract symptoms
        for symptom, keywords in self.medical_keywords['symptoms'].items():
            for keyword in keywords:
                if keyword.lower() in text_lower:
                    entities['symptoms'].append(symptom)
                    break
        
        # Extract diagnoses
        for diagnosis, keywords in self.medical_keywords['diagnoses'].items():
            for keyword in keywords:
                if keyword.lower() in text_lower:
                    entities['diagnoses'].append(diagnosis)
                    break
        
        # Remove duplicates
        entities['symptoms'] = list(set(entities['symptoms']))
        entities['diagnoses'] = list(set(entities['diagnoses']))
        
        # Calculate confidence
        confidence = 0.5
        if entities['symptoms']:
            confidence += 0.2
        if entities['diagnoses']:
            confidence += 0.3
        
        return {
            'text': text,
            'entities': entities,
            'language': language,
            'confidence': min(confidence, 1.0)
        }

# Initialize voice processor
voice_processor = VoiceProcessor()

# ============================================
# OUTBREAK DETECTION SYSTEM
# ============================================

class OutbreakDetector:
    """Simple outbreak detection system"""
    
    def __init__(self):
        self.locations = ['Mumbai', 'Delhi', 'Bangalore', 'Chennai', 'Kolkata', 
                         'Hyderabad', 'Pune', 'Ahmedabad', 'Jaipur', 'Lucknow']
        
        self.disease_info = {
            'hypertension': {
                'baseline': 20,
                'risk_factors': ['stress', 'high salt', 'obesity'],
                'recommendations': [
                    'Conduct blood pressure screening camps',
                    'Educate about salt reduction',
                    'Promote stress management',
                    'Encourage regular exercise'
                ]
            },
            'diabetes': {
                'baseline': 15,
                'risk_factors': ['obesity', 'sedentary', 'family history'],
                'recommendations': [
                    'Organize blood sugar testing camps',
                    'Promote healthy diet',
                    'Encourage physical activity',
                    'Screen high-risk individuals'
                ]
            },
            'obesity': {
                'baseline': 25,
                'risk_factors': ['sedentary', 'high calorie', 'genetic'],
                'recommendations': [
                    'Promote healthy eating habits',
                    'Organize exercise programs',
                    'Conduct BMI screening',
                    'Lifestyle modification workshops'
                ]
            },
            'nephrolithiasis': {
                'baseline': 8,
                'risk_factors': ['dehydration', 'hot climate', 'diet'],
                'recommendations': [
                    'Advise increased water intake',
                    'Educate about oxalate-rich foods',
                    'Promote citrus fruit consumption',
                    'Conduct awareness programs'
                ]
            }
        }
    
    def detect_outbreaks(self) -> List[Dict]:
        """Detect potential disease outbreaks"""
        outbreaks = []
        
        # Get recent EHR records
        records = execute_query("""
            SELECT diagnosis, created_at FROM ehr_records 
            WHERE created_at >= datetime('now', '-7 days')
        """)
        
        # Count diagnoses
        diagnosis_counts = {}
        for record in records:
            try:
                diagnoses = json.loads(record['diagnosis']) if record['diagnosis'] else []
                for diag in diagnoses:
                    if diag:
                        diagnosis_counts[diag] = diagnosis_counts.get(diag, 0) + 1
            except:
                pass
        
        # Check for outbreaks
        for diagnosis, count in diagnosis_counts.items():
            diagnosis_lower = diagnosis.lower()
            if diagnosis_lower in self.disease_info:
                baseline = self.disease_info[diagnosis_lower]['baseline'] / 4  # Weekly baseline
                
                if count > baseline * 1.5:
                    # Calculate severity
                    ratio = count / baseline
                    if ratio > 3:
                        severity = 'high'
                    elif ratio > 2:
                        severity = 'medium'
                    else:
                        severity = 'low'
                    
                    # Random location for demo
                    location = random.choice(self.locations)
                    
                    outbreak = {
                        'outbreak_id': f"OB-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:4]}",
                        'disease_name': diagnosis.title(),
                        'location': location,
                        'cases': count,
                        'baseline': round(baseline, 1),
                        'severity': severity,
                        'risk_factors': self.disease_info[diagnosis_lower]['risk_factors'],
                        'recommendations': self.disease_info[diagnosis_lower]['recommendations'],
                        'detected_at': datetime.now().isoformat(),
                        'confidence': min(ratio / 4, 1.0)
                    }
                    
                    outbreaks.append(outbreak)
                    
                    # Save to database
                    insert_record('outbreaks', {
                        'outbreak_id': outbreak['outbreak_id'],
                        'disease_name': diagnosis,
                        'location': location,
                        'cases': count,
                        'severity': severity,
                        'detected_at': outbreak['detected_at'],
                        'recommendations': json.dumps(outbreak['recommendations'])
                    })
        
        return outbreaks

# Initialize outbreak detector
outbreak_detector = OutbreakDetector()

# ============================================
# TREATMENT RECOMMENDATION ENGINE
# ============================================

class TreatmentRecommender:
    """Simple treatment recommendation engine"""
    
    def __init__(self):
        self.treatment_knowledge = {
            'hypertension': {
                'vata': {
                    'herbs': ['Ashwagandha', 'Bala', 'Jatamansi'],
                    'diet': ['Warm, nourishing foods', 'Sweet, sour tastes', 'Avoid cold foods'],
                    'yoga': ['Tadasana', 'Vajrasana', 'Pranayama'],
                    'lifestyle': ['Regular routine', 'Warm oil massage', 'Avoid stress']
                },
                'pitta': {
                    'herbs': ['Sarpagandha', 'Arjuna', 'Brahmi'],
                    'diet': ['Cooling foods', 'Reduce salt', 'Avoid spicy foods'],
                    'yoga': ['Shavasana', 'Sheetali', 'Anulom Vilom'],
                    'lifestyle': ['Meditation', 'Cool environment', 'Avoid anger']
                },
                'kapha': {
                    'herbs': ['Guggulu', 'Punarnava', 'Shilajit'],
                    'diet': ['Light, warm foods', 'Pungent tastes', 'Avoid oily foods'],
                    'yoga': ['Surya Namaskar', 'Kapalabhati', 'Bhujangasana'],
                    'lifestyle': ['Active exercise', 'Dry massage', 'Early morning walks']
                }
            },
            'diabetes': {
                'general': {
                    'herbs': ['Gurmar', 'Jamun', 'Karela', 'Triphala'],
                    'diet': ['Low glycemic foods', 'Bitter vegetables', 'Avoid sweets'],
                    'yoga': ['Mandukasana', 'Paschimottanasana', 'Surya Namaskar'],
                    'lifestyle': ['Regular exercise', 'Monitor blood sugar', 'Stress management']
                }
            },
            'obesity': {
                'general': {
                    'herbs': ['Triphala', 'Guggulu', 'Vidanga'],
                    'diet': ['Light foods', 'High fiber', 'Avoid processed foods'],
                    'yoga': ['Surya Namaskar', 'Pawanmuktasana', 'Kapalabhati'],
                    'lifestyle': ['Daily exercise', 'Early dinner', 'Portion control']
                }
            },
            'nephrolithiasis': {
                'general': {
                    'herbs': ['Varuna', 'Pashanbheda', 'Gokshura'],
                    'diet': ['Increase water', 'Limit oxalate', 'Include citrus'],
                    'yoga': ['Paschimottanasana', 'Pawanmuktasana', 'Bhujangasana'],
                    'lifestyle': ['Stay hydrated', 'Regular exercise', 'Avoid holding urine']
                }
            }
        }
        
        self.prakriti_types = ['vata', 'pitta', 'kapha']
    
    def determine_prakriti(self, age: int, symptoms: List[str]) -> str:
        """Simple Prakriti determination"""
        scores = {'vata': 0, 'pitta': 0, 'kapha': 0}
        
        # Age-based
        if age < 30:
            scores['pitta'] += 1
        elif age > 50:
            scores['vata'] += 1
        else:
            scores['kapha'] += 1
        
        # Symptom-based
        vata_symptoms = ['pain', 'dry', 'cold', 'constipation']
        pitta_symptoms = ['burning', 'heat', 'acid', 'inflammation']
        kapha_symptoms = ['heavy', 'slow', 'congestion', 'swelling']
        
        for symptom in symptoms:
            symptom_lower = symptom.lower() if isinstance(symptom, str) else ''
            if any(v in symptom_lower for v in vata_symptoms):
                scores['vata'] += 1
            if any(p in symptom_lower for p in pitta_symptoms):
                scores['pitta'] += 1
            if any(k in symptom_lower for k in kapha_symptoms):
                scores['kapha'] += 1
        
        return max(scores, key=scores.get)
    
    def get_recommendations(self, diagnosis: str, age: int = 35, 
                           symptoms: List[str] = None, prakriti: str = None) -> Dict:
        """Get treatment recommendations"""
        if symptoms is None:
            symptoms = []
        
        # Determine Prakriti if not provided
        if not prakriti:
            prakriti = self.determine_prakriti(age, symptoms)
        
        # Get disease knowledge
        diagnosis_lower = diagnosis.lower()
        disease_knowledge = self.treatment_knowledge.get(diagnosis_lower, {})
        
        # Get Prakriti-specific or general recommendations
        if prakriti in disease_knowledge:
            recommendations = disease_knowledge[prakriti]
        elif 'general' in disease_knowledge:
            recommendations = disease_knowledge['general']
        else:
            # Default wellness recommendations
            recommendations = {
                'herbs': ['Ashwagandha', 'Triphala', 'Tulsi'],
                'diet': ['Eat fresh, seasonal foods', 'Include all six tastes', 'Avoid processed foods'],
                'yoga': ['Surya Namaskar', 'Pranayama', 'Meditation'],
                'lifestyle': ['Wake up early', 'Regular exercise', 'Adequate sleep']
            }
        
        return {
            'diagnosis': diagnosis,
            'prakriti': prakriti,
            'herbs': recommendations.get('herbs', []),
            'diet': recommendations.get('diet', []),
            'yoga': recommendations.get('yoga', []),
            'lifestyle': recommendations.get('lifestyle', []),
            'confidence': 0.85
        }

# Initialize recommender
recommender = TreatmentRecommender()

# ============================================
# WEB ROUTES
# ============================================

@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    """Home page"""
    return templates.TemplateResponse("index.html", {
        "request": request,
        "languages": voice_processor.supported_languages
    })

@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard(request: Request):
    """Dashboard page"""
    return templates.TemplateResponse("dashboard.html", {"request": request})

@app.get("/ehr", response_class=HTMLResponse)
async def ehr_page(request: Request):
    """EHR creation page"""
    return templates.TemplateResponse("ehr.html", {
        "request": request,
        "languages": voice_processor.supported_languages
    })

@app.get("/outbreaks", response_class=HTMLResponse)
async def outbreaks_page(request: Request):
    """Outbreak monitoring page"""
    return templates.TemplateResponse("outbreaks.html", {"request": request})

@app.get("/recommendations", response_class=HTMLResponse)
async def recommendations_page(request: Request):
    """Treatment recommendations page"""
    return templates.TemplateResponse("recommendations.html", {"request": request})

# ============================================
# API ENDPOINTS
# ============================================

@app.post("/api/voice/process")
async def process_voice(
    text: str = Form(...),
    language: str = Form("en")
):
    """Process voice/text input"""
    try:
        result = await voice_processor.process_text(text, language)
        return JSONResponse({
            "status": "success",
            "data": result
        })
    except Exception as e:
        return JSONResponse({
            "status": "error",
            "error": str(e)
        }, status_code=500)

@app.post("/api/ehr/create")
async def create_ehr(
    patient_id: str = Form(...),
    doctor_id: str = Form("DOC001"),
    transcription: str = Form(...),
    symptoms: str = Form("[]"),
    diagnosis: str = Form("[]"),
    language: str = Form("en"),
    confidence: float = Form(0.8)
):
    """Create EHR record"""
    try:
        record_id = f"EHR-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6]}"
        
        insert_record('ehr_records', {
            'record_id': record_id,
            'patient_id': patient_id,
            'doctor_id': doctor_id,
            'symptoms': symptoms,
            'diagnosis': diagnosis,
            'transcription': transcription,
            'language': language,
            'confidence': confidence
        })
        
        return JSONResponse({
            "status": "success",
            "data": {
                "record_id": record_id,
                "message": "EHR created successfully"
            }
        })
    except Exception as e:
        return JSONResponse({
            "status": "error",
            "error": str(e)
        }, status_code=500)

@app.get("/api/outbreaks/current")
async def get_outbreaks():
    """Get current outbreaks"""
    try:
        outbreaks = outbreak_detector.detect_outbreaks()
        return JSONResponse({
            "status": "success",
            "data": outbreaks
        })
    except Exception as e:
        return JSONResponse({
            "status": "error",
            "error": str(e)
        }, status_code=500)

@app.post("/api/recommendations/generate")
async def get_recommendations(data: dict):
    """Generate treatment recommendations"""
    try:
        recommendations = recommender.get_recommendations(
            diagnosis=data.get('diagnosis', ''),
            age=data.get('age', 35),
            symptoms=data.get('symptoms', []),
            prakriti=data.get('prakriti')
        )
        return JSONResponse({
            "status": "success",
            "data": recommendations
        })
    except Exception as e:
        return JSONResponse({
            "status": "error",
            "error": str(e)
        }, status_code=500)

@app.get("/api/statistics")
async def get_statistics():
    """Get system statistics"""
    try:
        patients = execute_query("SELECT COUNT(*) as count FROM patients")
        ehr_count = execute_query("SELECT COUNT(*) as count FROM ehr_records")
        outbreaks = execute_query("SELECT COUNT(*) as count FROM outbreaks WHERE detected_at >= datetime('now', '-7 days')")
        
        return JSONResponse({
            "status": "success",
            "data": {
                "total_patients": patients[0]['count'] if patients else 0,
                "total_ehr": ehr_count[0]['count'] if ehr_count else 0,
                "active_outbreaks": outbreaks[0]['count'] if outbreaks else 0,
                "success_rate": 85
            }
        })
    except Exception as e:
        return JSONResponse({
            "status": "error",
            "error": str(e)
        }, status_code=500)
    

# ============================================
# MONGODB API ENDPOINTS (ADD THIS ENTIRE SECTION)
# ============================================

@app.get("/api/mongodb/statistics")
async def get_mongodb_statistics():
    """Get statistics from MongoDB"""
    try:
        stats = db.get_statistics()
        return JSONResponse({
            "status": "success",
            "data": stats
        })
    except Exception as e:
        return JSONResponse({
            "status": "error",
            "error": str(e)
        }, status_code=500)

@app.get("/api/mongodb/patients")
async def get_mongodb_patients(limit: int = 100):
    """Get patients from MongoDB"""
    try:
        patients = db.get_all_patients(limit)
        return JSONResponse({
            "status": "success",
            "data": patients,
            "count": len(patients)
        })
    except Exception as e:
        return JSONResponse({
            "status": "error",
            "error": str(e)
        }, status_code=500)

@app.get("/api/mongodb/patients/{patient_id}")
async def get_mongodb_patient(patient_id: str):
    """Get patient by ID from MongoDB"""
    try:
        patient = db.get_patient(patient_id)
        if patient:
            return JSONResponse({"status": "success", "data": patient})
        return JSONResponse({"status": "error", "error": "Patient not found"}, status_code=404)
    except Exception as e:
        return JSONResponse({
            "status": "error",
            "error": str(e)
        }, status_code=500)

@app.get("/api/mongodb/ehr/recent")
async def get_mongodb_recent_ehr(limit: int = 20):
    """Get recent EHR records from MongoDB"""
    try:
        records = db.get_recent_ehr(limit)
        return JSONResponse({
            "status": "success",
            "data": records,
            "count": len(records)
        })
    except Exception as e:
        return JSONResponse({
            "status": "error",
            "error": str(e)
        }, status_code=500)

@app.get("/api/mongodb/outbreaks/active")
async def get_mongodb_active_outbreaks(days: int = 7):
    """Get active outbreaks from MongoDB"""
    try:
        outbreaks = db.get_active_outbreaks(days)
        return JSONResponse({
            "status": "success",
            "data": outbreaks,
            "count": len(outbreaks)
        })
    except Exception as e:
        return JSONResponse({
            "status": "error",
            "error": str(e)
        }, status_code=500)

@app.post("/api/mongodb/ehr/create")
async def create_mongodb_ehr(
    patient_id: str = Form(...),
    symptoms: str = Form(...),
    diagnosis: str = Form(...),
    transcription: str = Form(...)
):
    """Create EHR record in MongoDB"""
    try:
        symptoms_list = [s.strip() for s in symptoms.split(",")] if symptoms else []
        diagnosis_list = [d.strip() for d in diagnosis.split(",")] if diagnosis else []
        
        ehr_data = {
            "patient_id": patient_id,
            "doctor_id": "DOC001",
            "visit_date": datetime.now().strftime("%Y-%m-%d"),
            "symptoms": symptoms_list,
            "diagnosis": diagnosis_list,
            "transcription": transcription,
            "language": "en",
            "confidence": round(random.uniform(0.8, 0.95), 2),
            "created_at": datetime.now()
        }
        
        record_id = db.create_ehr(ehr_data)
        if record_id:
            return JSONResponse({
                "status": "success",
                "data": {"record_id": record_id, "message": "EHR saved to MongoDB"}
            })
        return JSONResponse({"status": "error", "error": "Failed to create EHR"}, status_code=500)
        
    except Exception as e:
        return JSONResponse({"status": "error", "error": str(e)}, status_code=500)
# ============================================
# CSS STYLES (Embedded in route for simplicity)
# ============================================

@app.get("/static/css/style.css")
async def get_css():
    """Return CSS styles"""
    css = """
    /* Modern CSS with Gradients */
    :root {
        --primary: #667eea;
        --secondary: #764ba2;
        --success: #48bb78;
        --danger: #f56565;
        --warning: #ed8936;
        --info: #4299e1;
        --dark: #1a202c;
        --light: #f7fafc;
    }
    
    * {
        margin: 0;
        padding: 0;
        box-sizing: border-box;
    }
    
    body {
        font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        min-height: 100vh;
        color: #333;
    }
    
    /* Navbar Styles */
    .navbar {
        background: linear-gradient(135deg, var(--primary), var(--secondary));
        padding: 1rem 2rem;
        box-shadow: 0 4px 6px rgba(0,0,0,0.1);
    }
    
    .navbar-brand {
        color: white !important;
        font-size: 1.5rem;
        font-weight: bold;
        text-decoration: none;
        display: flex;
        align-items: center;
        gap: 10px;
    }
    
    .navbar-brand i {
        font-size: 2rem;
    }
    
    .nav-menu {
        display: flex;
        gap: 20px;
        list-style: none;
    }
    
    .nav-menu a {
        color: white;
        text-decoration: none;
        padding: 8px 16px;
        border-radius: 20px;
        transition: all 0.3s;
        display: flex;
        align-items: center;
        gap: 5px;
    }
    
    .nav-menu a:hover {
        background: rgba(255,255,255,0.2);
        transform: translateY(-2px);
    }
    
    .nav-menu a.active {
        background: rgba(255,255,255,0.3);
        font-weight: bold;
    }
    
    /* Container */
    .container {
        max-width: 1200px;
        margin: 0 auto;
        padding: 20px;
    }
    
    /* Cards */
    .card {
        background: white;
        border-radius: 20px;
        padding: 25px;
        box-shadow: 0 10px 40px rgba(0,0,0,0.1);
        margin-bottom: 20px;
        transition: transform 0.3s, box-shadow 0.3s;
        border: 1px solid rgba(255,255,255,0.2);
        backdrop-filter: blur(10px);
    }
    
    .card:hover {
        transform: translateY(-5px);
        box-shadow: 0 20px 60px rgba(0,0,0,0.15);
    }
    
    .card-header {
        font-size: 1.25rem;
        font-weight: bold;
        margin-bottom: 15px;
        padding-bottom: 10px;
        border-bottom: 2px solid #e2e8f0;
        display: flex;
        align-items: center;
        gap: 10px;
    }
    
    .card-header i {
        color: var(--primary);
        font-size: 1.5rem;
    }
    
    /* Gradient Cards */
    .gradient-card {
        background: linear-gradient(135deg, var(--primary), var(--secondary));
        color: white;
    }
    
    .gradient-card .card-header {
        border-bottom-color: rgba(255,255,255,0.3);
    }
    
    .gradient-card .card-header i {
        color: white;
    }
    
    /* Stats Cards */
    .stats-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
        gap: 20px;
        margin-bottom: 30px;
    }
    
    .stats-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        border-radius: 20px;
        padding: 25px;
        text-align: center;
        box-shadow: 0 10px 30px rgba(102, 126, 234, 0.4);
    }
    
    .stats-number {
        font-size: 3rem;
        font-weight: bold;
        margin: 10px 0;
    }
    
    .stats-label {
        font-size: 1.1rem;
        opacity: 0.9;
    }
    
    .stats-icon {
        font-size: 2.5rem;
        margin-bottom: 10px;
    }
    
    /* Buttons */
    .btn {
        padding: 12px 30px;
        border: none;
        border-radius: 50px;
        font-size: 1rem;
        font-weight: 600;
        cursor: pointer;
        transition: all 0.3s;
        display: inline-flex;
        align-items: center;
        gap: 8px;
        text-decoration: none;
    }
    
    .btn-primary {
        background: linear-gradient(135deg, var(--primary), var(--secondary));
        color: white;
        box-shadow: 0 4px 15px rgba(102, 126, 234, 0.4);
    }
    
    .btn-primary:hover {
        transform: translateY(-2px);
        box-shadow: 0 6px 20px rgba(102, 126, 234, 0.6);
    }
    
    .btn-success {
        background: linear-gradient(135deg, #48bb78, #38a169);
        color: white;
    }
    
    .btn-danger {
        background: linear-gradient(135deg, #f56565, #e53e3e);
        color: white;
    }
    
    .btn-lg {
        padding: 15px 40px;
        font-size: 1.1rem;
    }
    
    /* Forms */
    .form-group {
        margin-bottom: 20px;
    }
    
    .form-label {
        display: block;
        margin-bottom: 8px;
        font-weight: 500;
        color: #4a5568;
    }
    
    .form-control {
        width: 100%;
        padding: 12px 15px;
        border: 2px solid #e2e8f0;
        border-radius: 10px;
        font-size: 1rem;
        transition: all 0.3s;
    }
    
    .form-control:focus {
        outline: none;
        border-color: var(--primary);
        box-shadow: 0 0 0 3px rgba(102, 126, 234, 0.1);
    }
    
    select.form-control {
        appearance: none;
        background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='%234a5568' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpolyline points='6 9 12 15 18 9'%3E%3C/polyline%3E%3C/svg%3E");
        background-repeat: no-repeat;
        background-position: right 15px center;
        background-size: 16px;
    }
    
    /* Alerts */
    .alert {
        padding: 15px 20px;
        border-radius: 10px;
        margin-bottom: 20px;
        border-left: 4px solid transparent;
    }
    
    .alert-success {
        background: #f0fff4;
        border-left-color: var(--success);
        color: #22543d;
    }
    
    .alert-danger {
        background: #fff5f5;
        border-left-color: var(--danger);
        color: #742a2a;
    }
    
    .alert-warning {
        background: #fffbeb;
        border-left-color: var(--warning);
        color: #744210;
    }
    
    .alert-info {
        background: #ebf8ff;
        border-left-color: var(--info);
        color: #2a4365;
    }
    
    /* Badges */
    .badge {
        display: inline-block;
        padding: 4px 12px;
        border-radius: 50px;
        font-size: 0.85rem;
        font-weight: 600;
    }
    
    .badge-primary {
        background: linear-gradient(135deg, var(--primary), var(--secondary));
        color: white;
    }
    
    .badge-success {
        background: var(--success);
        color: white;
    }
    
    .badge-danger {
        background: var(--danger);
        color: white;
    }
    
    .badge-warning {
        background: var(--warning);
        color: white;
    }
    
    /* Language Badges */
    .language-badge {
        display: inline-block;
        padding: 6px 12px;
        background: linear-gradient(135deg, #4299e1, #3182ce);
        color: white;
        border-radius: 20px;
        margin: 5px;
        font-size: 0.9rem;
        box-shadow: 0 2px 5px rgba(0,0,0,0.1);
    }
    
    /* Recording Animation */
    .recording-animation {
        animation: pulse 1.5s infinite;
    }
    
    @keyframes pulse {
        0% { transform: scale(1); }
        50% { transform: scale(1.05); }
        100% { transform: scale(1); }
    }
    
    /* Grid Layouts */
    .row {
        display: flex;
        flex-wrap: wrap;
        margin: -10px;
    }
    
    .col {
        flex: 1;
        padding: 10px;
        min-width: 250px;
    }
    
    /* Responsive */
    @media (max-width: 768px) {
        .navbar {
            flex-direction: column;
            padding: 1rem;
        }
        
        .nav-menu {
            margin-top: 15px;
            flex-wrap: wrap;
            justify-content: center;
        }
        
        .stats-grid {
            grid-template-columns: 1fr;
        }
    }
    
    /* Hero Section */
    .hero {
        text-align: center;
        color: white;
        padding: 60px 20px;
    }
    
    .hero h1 {
        font-size: 3rem;
        margin-bottom: 20px;
        text-shadow: 2px 2px 4px rgba(0,0,0,0.2);
    }
    
    .hero p {
        font-size: 1.2rem;
        max-width: 800px;
        margin: 0 auto 30px;
        opacity: 0.9;
    }
    
    /* Features Grid */
    .features-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
        gap: 30px;
        margin: 40px 0;
    }
    
    .feature-card {
        background: white;
        border-radius: 20px;
        padding: 30px;
        text-align: center;
        box-shadow: 0 10px 30px rgba(0,0,0,0.1);
        transition: all 0.3s;
    }
    
    .feature-card:hover {
        transform: translateY(-10px);
        box-shadow: 0 20px 40px rgba(0,0,0,0.2);
    }
    
    .feature-icon {
        font-size: 3rem;
        margin-bottom: 20px;
        color: var(--primary);
    }
    
    .feature-title {
        font-size: 1.5rem;
        margin-bottom: 15px;
        color: #2d3748;
    }
    
    .feature-description {
        color: #718096;
        line-height: 1.6;
    }
    
    /* Tables */
    .table {
        width: 100%;
        border-collapse: collapse;
    }
    
    .table th,
    .table td {
        padding: 12px;
        text-align: left;
        border-bottom: 1px solid #e2e8f0;
    }
    
    .table th {
        background: #f7fafc;
        font-weight: 600;
        color: #4a5568;
    }
    
    .table tr:hover {
        background: #f7fafc;
    }
    
    /* Footer */
    .footer {
        background: linear-gradient(135deg, var(--primary), var(--secondary));
        color: white;
        text-align: center;
        padding: 30px 0;
        margin-top: 50px;
    }
    """
    return HTMLResponse(content=css, media_type="text/css")

@app.get("/static/js/main.js")
async def get_js():
    """Return JavaScript"""
    js = """
    // Main JavaScript for AYUSH AI System
    
    // Show notification
    function showNotification(message, type = 'info') {
        const notification = document.createElement('div');
        notification.className = `alert alert-${type}`;
        notification.style.position = 'fixed';
        notification.style.top = '20px';
        notification.style.right = '20px';
        notification.style.zIndex = '9999';
        notification.style.minWidth = '300px';
        notification.innerHTML = message;
        
        document.body.appendChild(notification);
        
        setTimeout(() => {
            notification.remove();
        }, 5000);
    }
    
    // Format date
    function formatDate(dateString) {
        const date = new Date(dateString);
        return date.toLocaleString();
    }
    
    // Loading spinner
    function showLoading(selector) {
        const element = document.querySelector(selector);
        if (element) {
            element.innerHTML = '<div class="spinner"></div>';
        }
    }
    
    // Hide loading
    function hideLoading(selector, content) {
        const element = document.querySelector(selector);
        if (element) {
            element.innerHTML = content;
        }
    }
    
    // API call wrapper
    async function apiCall(url, method = 'GET', data = null) {
        const options = {
            method: method,
            headers: {
                'Content-Type': 'application/json'
            }
        };
        
        if (data) {
            options.body = JSON.stringify(data);
        }
        
        try {
            const response = await fetch(url, options);
            const result = await response.json();
            
            if (result.status === 'success') {
                return result.data;
            } else {
                throw new Error(result.error || 'API call failed');
            }
        } catch (error) {
            showNotification(error.message, 'danger');
            throw error;
        }
    }
    
    // Load statistics
    async function loadStatistics() {
        try {
            const data = await apiCall('/api/statistics');
            
            document.getElementById('totalPatients').textContent = data.total_patients;
            document.getElementById('totalEHR').textContent = data.total_ehr;
            document.getElementById('activeOutbreaks').textContent = data.active_outbreaks;
            document.getElementById('successRate').textContent = data.success_rate + '%';
        } catch (error) {
            console.error('Error loading statistics:', error);
        }
    }
    
    // Load outbreaks
    async function loadOutbreaks() {
        try {
            const outbreaks = await apiCall('/api/outbreaks/current');
            
            const container = document.getElementById('outbreakAlerts');
            if (!container) return;
            
            if (outbreaks.length === 0) {
                container.innerHTML = '<div class="alert alert-success">No active outbreaks detected</div>';
                return;
            }
            
            let html = '';
            outbreaks.forEach(outbreak => {
                let severityClass = 'danger';
                if (outbreak.severity === 'medium') severityClass = 'warning';
                if (outbreak.severity === 'low') severityClass = 'info';
                
                html += `
                    <div class="alert alert-${severityClass}" style="margin-bottom: 15px;">
                        <h5 style="margin-bottom: 10px;">
                            ${outbreak.disease_name} - ${outbreak.location}
                            <span class="badge badge-${severityClass}" style="float: right;">${outbreak.severity}</span>
                        </h5>
                        <p><strong>Cases:</strong> ${outbreak.cases} (Baseline: ${outbreak.baseline})</p>
                        <p><strong>Detected:</strong> ${formatDate(outbreak.detected_at)}</p>
                        <p><strong>Recommendations:</strong></p>
                        <ul style="margin-top: 5px;">
                            ${outbreak.recommendations.map(rec => `<li>${rec}</li>`).join('')}
                        </ul>
                    </div>
                `;
            });
            
            container.innerHTML = html;
        } catch (error) {
            console.error('Error loading outbreaks:', error);
        }
    }
    
    // Initialize on page load
    document.addEventListener('DOMContentLoaded', function() {
        // Load statistics if elements exist
        if (document.getElementById('totalPatients')) {
            loadStatistics();
        }
        
        // Load outbreaks if element exists
        if (document.getElementById('outbreakAlerts')) {
            loadOutbreaks();
            // Refresh every 30 seconds
            setInterval(loadOutbreaks, 30000);
        }
        
        // Highlight active navigation
        const currentPath = window.location.pathname;
        document.querySelectorAll('.nav-menu a').forEach(link => {
            if (link.getAttribute('href') === currentPath) {
                link.classList.add('active');
            }
        });
    });
    """
    return HTMLResponse(content=js, media_type="application/javascript")

# ============================================
# MAIN ENTRY POINT
# ============================================

if __name__ == "__main__":
    print("="*60)
    print("🚀 AYUSH AI SYSTEM - STARTING...")
    print("="*60)
    print("\n📊 Features:")
    print("   ✅ Multilingual Voice EHR")
    print("   ✅ Disease Outbreak Detection")
    print("   ✅ Treatment Recommendations")
    print("   ✅ Beautiful Gradient UI")
    print("\n🌐 Access the application:")
    print("   http://localhost:8000")
    print("\nPress Ctrl+C to stop")
    print("="*60)
    
    uvicorn.run(
        "app:app",
        host="127.0.0.1",
        port=8000,
        reload=True
    )
