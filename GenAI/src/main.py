from fastapi import FastAPI, File, UploadFile, HTTPException, Form
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import fitz  # PyMuPDF
import os
import re
import json
import uuid
from docx import Document
from typing import Dict, Any
from dotenv import load_dotenv
import google.generativeai as genai
import openai
import requests
import traceback

# -------------------- ENV SETUP --------------------
load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")

required_keys = {
    "GEMINI_API_KEY": GEMINI_API_KEY,
    "OPENAI_API_KEY": OPENAI_API_KEY,
    "GROQ_API_KEY": GROQ_API_KEY,
    "OPENROUTER_API_KEY": OPENROUTER_API_KEY
}
for key, val in required_keys.items():
    if not val:
        raise RuntimeError(f"{key} is missing in .env file")

genai.configure(api_key=GEMINI_API_KEY)
gemini_model = genai.GenerativeModel("models/gemini-2.0-flash")

app = FastAPI(title="Interview Q&A Generator API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR = "uploaded_files"
os.makedirs(UPLOAD_DIR, exist_ok=True)

def extract_text(file_path):
    text = ""
    ext = os.path.splitext(file_path)[1].lower()
    try:
        if ext == ".pdf":
            with fitz.open(file_path) as doc:
                for page in doc:
                    text += page.get_text()
        elif ext == ".docx":
            doc = Document(file_path)
            for para in doc.paragraphs:
                text += para.text + "\n"
        else:
            return "Error: Unsupported file format."
        return text if text.strip() else "Error: No text extracted."
    except Exception as e:
        return f"Error extracting text: {str(e)}"

def extract_personal_details(text: str) -> Dict[str, str]:
    details = {"Name": "", "Email": "", "Phone": "", "Address": "", "Location": "", "Experience_Status": "", "Certifications": ""}
    email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
    phone_pattern = r'(\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}'

    email_matches = re.findall(email_pattern, text)
    if email_matches:
        details["Email"] = email_matches[0]

    phone_match = re.search(phone_pattern, text)
    if phone_match:
        details["Phone"] = phone_match.group(0)

    lines = [line.strip() for line in text.split('\n') if line.strip()]
    for line in lines[:5]:
        words = line.split()
        if len(words) >= 2 and all(w[0].isupper() for w in words[:2]):
            details["Name"] = line
            break

    address_pattern = r'\d{1,5}\s+[\w\s,.#-]+?(?:St\.?|Street|Ave\.?|Avenue|Rd\.?|Road|Ln\.?|Lane|Blvd\.?|Boulevard|Drive|Dr\.?)'
    address_match = re.search(address_pattern, text, re.IGNORECASE)
    if address_match:
        details["Address"] = address_match.group(0).strip()

    location_pattern = r'\b[A-Z][a-z]+,\s*[A-Z]{2}\b'
    location_match = re.search(location_pattern, text)
    if location_match:
        details["Location"] = location_match.group(0)

    exp_pattern = r'\b(\d+\+?\s*(years?|yrs?)\s*experience)\b'
    match = re.search(exp_pattern, text, re.IGNORECASE)
    details["Experience_Status"] = f"Experienced ({match.group(1)})" if match else "Fresher"

    cert_pattern = r'\b(?:AWS|Azure|GCP|Python|Java|Scrum|PMP|Data Science|DevOps|Tableau|CISSP|CEH|Six Sigma)\b'
    certs = re.findall(cert_pattern, text, re.IGNORECASE)
    details["Certifications"] = ", ".join(set(certs)) if certs else "None"

    return details

def safe_json_extract(response_text: str) -> Dict[str, Any]:
    try:
        return json.loads(response_text)
    except json.JSONDecodeError:
        match = re.search(r'({[\s\S]+})', response_text)
        if match:
            try:
                return json.loads(match.group(1))
            except:
                pass
        return {"error": "Invalid JSON format", "raw_output": response_text}

def call_llm_model(prompt: str, model: str) -> str:
    model = model.lower()
    print(f"\n🔍 Calling model: {model}\n")

    if model not in ["auto", "gemini", "openai", "groq", "openrouter"]:
        raise HTTPException(status_code=400, detail="Invalid model selected")

    # Auto fallback order
    if model == "auto":
        for candidate in ["gemini", "openai", "groq", "openrouter"]:
            try:
                print(f"⚙️ Trying {candidate}...")
                result = call_llm_model(prompt, candidate)
                return f'{{"model_used": "{candidate}", "result": {json.dumps(result)}}}'
            except Exception as e:
                print(f"❌ Failed with {candidate}: {str(e)}")
        raise HTTPException(status_code=500, detail="All models failed in auto mode")

    try:
        if model == "gemini":
            response = gemini_model.generate_content(prompt)
            return response.text

        elif model == "openai":
            openai.api_key = OPENAI_API_KEY
            response = openai.ChatCompletion.create(
                model="gpt-3.5-turbo",
                messages=[{"role": "user", "content": prompt}]
            )
            return response.choices[0].message["content"]

        elif model == "groq":
            headers = {
                "Authorization": f"Bearer {GROQ_API_KEY}",
                "Content-Type": "application/json"
            }
            data = {
                "model": "llama3-8b-8192",
                "messages": [{"role": "user", "content": prompt}]
            }
            res = requests.post("https://api.groq.com/openai/v1/chat/completions", headers=headers, json=data)
            res.raise_for_status()
            return res.json()['choices'][0]['message']['content']

        elif model == "openrouter":
            headers = {
                "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                "Content-Type": "application/json"
            }
            data = {
                "model": "gpt-3.5-turbo",  # ✅ Corrected
                "messages": [{"role": "user", "content": prompt}]
            }
            res = requests.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=data)
            print("📨 OpenRouter response:", res.text)
            res.raise_for_status()
            return res.json()['choices'][0]['message']['content']

    except Exception as e:
        print("❌ Exception in call_llm_model():")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Model error: {str(e)}")

def generate_qa(jd_text: str, resume_text: str, model: str) -> Dict[str, Any]:
    prompt = f"""You are an AI that generates technical interview questions and answers in JSON format.

Job Description:
{jd_text}

Resume:
{resume_text}

Respond with structured JSON like:
{{
  "identified_skills": ["Python", "SQL"],
  "questions": {{
    "Python": {{
      "basic": ["What is a list?"],
      "intermediate": ["What is a generator?"],
      "advanced": ["What are metaclasses?"]
    }}
  }}
}}"""
    response = call_llm_model(prompt, model)
    parsed = safe_json_extract(response)
    if model == "auto" and isinstance(parsed, dict) and "result" in parsed:
        result = safe_json_extract(parsed["result"])
        result["model_used"] = parsed.get("model_used", "auto") + "-latest"
        return result
    else:
        parsed["model_used"] = {
            "gemini": "gemini-2.0-flash",
            "openai": "gpt-3.5-turbo",
            "groq": "llama3-8b-8192",
            "openrouter": "gpt-3.5-turbo",
            "auto": "auto-latest"
        }.get(model, model)
        return parsed

def generate_followup(answer: str, model: str) -> Dict[str, str]:
    prompt = f"""You are an AI that generates a follow-up technical interview question and answer based on the given answer.

Candidate's Answer:
{answer}

Respond in JSON format:
{{"question": "...", "answer": "..."}}
"""
    response = call_llm_model(prompt, model)
    parsed = safe_json_extract(response)
    if model == "auto" and isinstance(parsed, dict) and "result" in parsed:
        result = safe_json_extract(parsed["result"])
        result["model_used"] = parsed.get("model_used", "auto") + "-latest"
        return result
    else:
        parsed["model_used"] = {
            "gemini": "gemini-2.0-flash",
            "openai": "gpt-3.5-turbo",
            "groq": "llama3-8b-8192",
            "openrouter": "gpt-3.5-turbo",
            "auto": "auto-latest"
        }.get(model, model)
        return parsed

@app.post("/upload")
def upload_file(file: UploadFile = File(...)):
    file_id = str(uuid.uuid4())
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in [".pdf", ".docx"]:
        raise HTTPException(status_code=400, detail="Unsupported file format")
    file_path = os.path.join(UPLOAD_DIR, f"{file_id}{ext}")
    with open(file_path, "wb") as f:
        f.write(file.file.read())

    extracted = extract_text(file_path)
    if extracted.startswith("Error"):
        return JSONResponse(content={"error": extracted})

    return {"text": extracted, "file_id": file_id, "filename": file.filename}

@app.post("/generate-qa")
def generate_qa_endpoint(jd: str = Form(...), resume: str = Form(...), model: str = Form("gemini")):
    result = generate_qa(jd, resume, model)
    return result

@app.post("/followup")
def followup_endpoint(answer: str = Form(...), model: str = Form("gemini")):
    result = generate_followup(answer, model)
    return result

@app.post("/extract-details")
def extract_details_endpoint(text: str = Form(...)):
    return extract_personal_details(text)

@app.get("/")
def root():
    return {"message": "Interview Q&A Generator API is running"}