"""
Simple EHR System - Copy this entire code into ehr_system.py
"""

import json
import sqlite3
from datetime import datetime
import os
from pathlib import Path

# Try to import optional packages
try:
    import speech_recognition as sr
    HAS_SPEECH = True
    print("✅ Speech recognition available")
except:
    HAS_SPEECH = False
    print("⚠️ Speech recognition not available")

try:
    import sounddevice as sd
    import numpy as np
    import scipy.io.wavfile as wav
    HAS_AUDIO = True
    print("✅ Audio recording available")
except:
    HAS_AUDIO = False
    print("⚠️ Audio recording not available")

class SimpleEHRSystem:
    def __init__(self):
        # Create directories
        Path("data").mkdir(exist_ok=True)
        Path("records").mkdir(exist_ok=True)
        
        self.db_path = "data/ehr.db"
        self.init_database()
        
        self.languages = {
            "1": {"code": "en", "name": "English"},
            "2": {"code": "hi", "name": "Hindi"},
            "3": {"code": "ta", "name": "Tamil"},
            "4": {"code": "te", "name": "Telugu"},
            "5": {"code": "bn", "name": "Bengali"},
            "6": {"code": "mr", "name": "Marathi"},
            "7": {"code": "gu", "name": "Gujarati"}
        }
        
    def init_database(self):
        """Initialize SQLite database"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Create patients table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS patients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                patient_id TEXT UNIQUE,
                name TEXT,
                age INTEGER,
                gender TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Create EHR records table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS ehr_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                record_id TEXT UNIQUE,
                patient_id TEXT,
                doctor_id TEXT,
                symptoms TEXT,
                diagnosis TEXT,
                treatment TEXT,
            transcription TEXT,
                confidence REAL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        conn.commit()
        conn.close()
        print(f"✅ Database created at {self.db_path}")
    
    def generate_id(self, prefix):
        """Generate unique ID"""
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        return f"{prefix}-{timestamp}"
    
    def add_patient(self):
        """Add a new patient"""
        print("\n--- Add New Patient ---")
        patient_id = input("Patient ID (or press Enter for auto): ").strip()
        if not patient_id:
            patient_id = self.generate_id("PAT")
        
        name = input("Patient Name: ").strip()
        age = input("Age: ").strip()
        gender = input("Gender (M/F): ").strip()
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO patients (patient_id, name, age, gender)
            VALUES (?, ?, ?, ?)
        ''', (patient_id, name, age, gender))
        
        conn.commit()
        conn.close()
        
        print(f"✅ Patient added with ID: {patient_id}")
        return patient_id
    
    def create_ehr(self):
        """Create a new EHR record"""
        print("\n--- Create New EHR Record ---")
        
        # Get patient
        patient_id = input("Enter Patient ID: ").strip()
        
        # Check if patient exists
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM patients WHERE patient_id = ?", (patient_id,))
        patient = cursor.fetchone()
        
        if not patient:
            print("❌ Patient not found!")
            conn.close()
            return
        
        # Get doctor ID
        doctor_id = input("Doctor ID (default: DOC001): ").strip() or "DOC001"
        
        # Input method
        print("\nInput Method:")
        print("1. Type symptoms manually")
        print("2. Record voice (if available)")
        
        choice = input("Choose (1-2): ").strip()
        
        transcription = ""
        if choice == "2" and HAS_AUDIO:
            transcription = self.record_audio()
        else:
            print("\nEnter patient symptoms and diagnosis:")
            print("(Type in any language, press Enter twice to finish)")
            lines = []
            while True:
                line = input()
                if line:
                    lines.append(line)
                else:
                    break
            transcription = " ".join(lines)
        
        # Simple keyword-based diagnosis extraction
        diagnosis = []
        symptoms = []
        
        # Common medical terms
        diagnosis_keywords = {
            "hypertension": ["high bp", "high blood pressure", "blood pressure"],
            "diabetes": ["sugar", "diabetes", "high sugar"],
            "obesity": ["overweight", "obese", "weight"],
            "nephrolithiasis": ["kidney stone", "stone", "renal stone"],
            "urolithiasis": ["urinary stone", "bladder stone"],
            "arthritis": ["joint pain", "arthritis", "joint swelling"]
        }
        
        symptom_keywords = {
            "fever": ["fever", "temperature", "बुखार"],
            "cough": ["cough", "खांसी"],
            "headache": ["headache", "सिरदर्द"],
            "pain": ["pain", "दर्द"],
            "fatigue": ["fatigue", "tired", "थकान"],
            "nausea": ["nausea", "vomit", "मतली"]
        }
        
        text_lower = transcription.lower()
        
        # Extract diagnosis
        for diag, keywords in diagnosis_keywords.items():
            for keyword in keywords:
                if keyword in text_lower:
                    diagnosis.append(diag)
                    break
        
        # Extract symptoms
        for symp, keywords in symptom_keywords.items():
            for keyword in keywords:
                if keyword in text_lower:
                    symptoms.append(symp)
                    break
        
        # Calculate confidence
        confidence = 0.5
        if diagnosis:
            confidence += 0.3
        if symptoms:
            confidence += 0.2
        
        record_id = self.generate_id("EHR")
        
        # Save to database
        cursor.execute('''
            INSERT INTO ehr_records 
            (record_id, patient_id, doctor_id, symptoms, diagnosis, transcription, confidence)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (
            record_id, 
            patient_id, 
            doctor_id,
            json.dumps(symptoms),
            json.dumps(diagnosis),
            transcription,
            min(confidence, 1.0)
        ))
        
        conn.commit()
        conn.close()
        
        print(f"\n✅ EHR Record Created: {record_id}")
        print(f"   Diagnoses: {diagnosis}")
        print(f"   Symptoms: {symptoms}")
        print(f"   Confidence: {confidence:.2f}")
        
        # Save transcription to file
        with open(f"records/{record_id}.txt", "w", encoding="utf-8") as f:
            f.write(transcription)
    
    def record_audio(self):
        """Record audio from microphone"""
        if not HAS_AUDIO:
            print("Audio recording not available")
            return input("Please type symptoms: ")
        
        try:
            print("\n🎤 Recording... Press Ctrl+C to stop")
            
            # Recording parameters
            duration = 10  # seconds
            sample_rate = 16000
            
            # Record audio
            recording = sd.rec(int(duration * sample_rate), 
                              samplerate=sample_rate, 
                              channels=1, 
                              dtype='int16')
            sd.wait()
            
            # Save temporarily
            temp_file = "temp_recording.wav"
            wav.write(temp_file, sample_rate, recording)
            
            # Transcribe if speech recognition available
            if HAS_SPEECH:
                recognizer = sr.Recognizer()
                with sr.AudioFile(temp_file) as source:
                    audio = recognizer.record(source)
                    try:
                        text = recognizer.recognize_google(audio)
                        print(f"📝 Transcribed: {text}")
                        os.remove(temp_file)
                        return text
                    except:
                        print("Could not transcribe audio")
            
            print("Audio saved but not transcribed")
            return "[Audio recording saved]"
            
        except Exception as e:
            print(f"Error recording: {e}")
            return input("Please type symptoms: ")
    
    def view_records(self):
        """View recent EHR records"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM ehr_records 
            ORDER BY created_at DESC 
            LIMIT 10
        ''')
        
        records = cursor.fetchall()
        conn.close()
        
        print(f"\n--- Recent Records ({len(records)}) ---")
        for record in records:
            print(f"\n📋 Record: {record[1]}")  # record_id
            print(f"   Patient: {record[2]}")
            print(f"   Doctor: {record[3]}")
            print(f"   Diagnosis: {json.loads(record[5])}")
            print(f"   Symptoms: {json.loads(record[4])}")
            print(f"   Confidence: {record[7]:.2f}")
            print(f"   Date: {record[8]}")
    
    def list_patients(self):
        """List all patients"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM patients ORDER BY created_at DESC")
        patients = cursor.fetchall()
        conn.close()
        
        print(f"\n--- Patients ({len(patients)}) ---")
        for patient in patients:
            print(f"   ID: {patient[1]}, Name: {patient[2]}, Age: {patient[3]}, Gender: {patient[4]}")
    
    def run(self):
        """Main menu"""
        while True:
            print("\n" + "="*50)
            print("   AYUSH EHR SYSTEM")
            print("="*50)
            print("1. Add New Patient")
            print("2. Create EHR Record")
            print("3. View Recent Records")
            print("4. List All Patients")
            print("5. Exit")
            print("-"*50)
            
            choice = input("Enter choice (1-5): ").strip()
            
            if choice == "1":
                self.add_patient()
            elif choice == "2":
                self.create_ehr()
            elif choice == "3":
                self.view_records()
            elif choice == "4":
                self.list_patients()
            elif choice == "5":
                print("\nGoodbye!")
                break
            else:
                print("Invalid choice!")

if __name__ == "__main__":
    print("Starting AYUSH EHR System...")
    system = SimpleEHRSystem()
    system.run()