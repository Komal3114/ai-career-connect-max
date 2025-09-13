from flask import Flask, request, jsonify, render_template, send_from_directory
from flask_cors import CORS
import os, json, re, datetime

app = Flask(__name__, template_folder='templates', static_folder='static')
CORS(app)

DATA_DIR = os.path.join(os.path.dirname(__file__), 'data')
os.makedirs(DATA_DIR, exist_ok=True)
JOBS_FILE = os.path.join(DATA_DIR, 'jobs.json')
USERS_FILE = os.path.join(DATA_DIR, 'users.json')

if not os.path.exists(JOBS_FILE):
    sample_jobs = [
        {"id": 1, "title": "Frontend Developer", "company":"TechCorp", "skills":["javascript","react","html","css"]},
        {"id": 2, "title": "Backend Developer", "company":"DataSystems", "skills":["python","django","rest","sql"]},
        {"id": 3, "title": "Data Analyst Intern", "company":"InsightLabs", "skills":["python","sql","excel","statistics"]},
        {"id": 4, "title": "Cloud Engineer", "company":"Cloudify", "skills":["aws","docker","kubernetes","linux"]},
        {"id": 5, "title": "QA Engineer", "company":"QualityFirst", "skills":["testing","selenium","python","automation"]}
    ]
    with open(JOBS_FILE,'w') as f:
        json.dump(sample_jobs,f,indent=2)
else:
    with open(JOBS_FILE,'r') as f:
        sample_jobs = json.load(f)

if not os.path.exists(USERS_FILE):
    with open(USERS_FILE,'w') as f:
        json.dump([], f)

# Simple utilities
def simple_skill_extractor(text):
    text = text.lower()
    tokens = re.findall(r'[a-zA-Z0-9+#]+', text)
    keywords = set(tokens)
    skill_vocab = set(s for job in sample_jobs for s in job['skills'])
    found = sorted([s for s in skill_vocab if s in keywords])
    return found

def match_jobs(skills):
    results = []
    for job in sample_jobs:
        common = set(skills) & set(job['skills'])
        score = len(common)
        results.append({"job": job, "match_skills": list(common), "score": score})
    results_sorted = sorted(results, key=lambda x: x['score'], reverse=True)
    return results_sorted

# ATS scorer: compare resume text to job skills and return score + suggestions
def ats_score_resume(resume_text, job_id=None):
    skills = simple_skill_extractor(resume_text)
    if job_id:
        job = next((j for j in sample_jobs if j['id']==job_id), None)
        if job:
            required = set(job['skills'])
            matched = set(skills) & required
            score = int( (len(matched) / max(1,len(required))) * 100 )
            missing = list(required - matched)
            suggestions = ["Include skills: " + ", ".join(missing)] if missing else ["Good match."]
            return {"score": score, "matched": list(matched), "missing": missing, "suggestions": suggestions}
    # generic score vs all jobs (top matched skills coverage)
    top_skills = set(s for job in sample_jobs for s in job['skills'])
    matched = set(skills) & top_skills
    score = int( (len(matched) / max(1,len(top_skills))) * 100 )
    return {"score": score, "matched": list(matched), "missing": [], "suggestions": ["Add more relevant technical keywords in skills section"]}

# Mock interview question bank
QUESTION_BANK = [
    {"id":1,"q":"Tell me about yourself." , "keywords":["experience","project","graduate","enthusiastic"]},
    {"id":2,"q":"Why do you want this job?" , "keywords":["interest","company","role","skills"]},
    {"id":3,"q":"Explain a challenging project you worked on." , "keywords":["challenge","solution","team","result","impact"]},
    {"id":4,"q":"Describe your experience with Python." , "keywords":["python","django","flask","pandas"]},
    {"id":5,"q":"How do you handle deadlines?" , "keywords":["prioritize","plan","communication","deliver"]},
]

def score_answer(answer, qid):
    # keyword matching simple
    answer_text = answer.lower()
    tokens = set(re.findall(r'[a-zA-Z0-9+#]+', answer_text))
    q = next((x for x in QUESTION_BANK if x['id']==qid), None)
    if not q:
        return {"score":0,"matched":[],"feedback":"Question not found."}
    required = set(q['keywords'])
    matched = list(required & tokens)
    score = int((len(matched)/len(required))*100) if required else 0
    feedback = []
    if score<50:
        feedback.append("Elaborate with examples and include keywords like: " + ", ".join(required - set(matched)))
    else:
        feedback.append("Good answer. Add specific metrics or results for stronger impact.")
    return {"score":score,"matched":matched,"feedback":feedback}

# Simple career guidance bot (rule-based)
FAQ_RESPONSES = {
    "default":"You can upload your resume and use the recommendation engine. For career counseling, try our mock interview and mentorship modules.",
    "internship":"Search the Internship Exchange and filter by skills; apply to verified companies.",
    "resume":"Use the ATS resume builder to include role-specific keywords and a clear skills section.",
    "skills":"Focus on both technical and soft skills; complete recommended courses shown in your dashboard."
}

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/jobs', methods=['GET'])
def get_jobs():
    return jsonify(sample_jobs)

@app.route('/api/register', methods=['POST'])
def register():
    data = request.json or {}
    name = data.get('name')
    email = data.get('email')
    if not name or not email:
        return jsonify({"error":"name and email required"}),400
    with open(USERS_FILE,'r') as f:
        users = json.load(f)
    users.append({"name":name,"email":email,"resume":"","created":str(datetime.datetime.utcnow())})
    with open(USERS_FILE,'w') as f:
        json.dump(users,f,indent=2)
    return jsonify({"message":"registered","user": {"name":name,"email":email}})

@app.route('/api/upload_resume', methods=['POST'])
def upload_resume():
    data = request.json or {}
    email = data.get('email')
    resume_text = data.get('resume_text', '')
    if not email or resume_text.strip()=='' :
        return jsonify({"error":"email and resume_text required"}),400
    with open(USERS_FILE,'r') as f:
        users = json.load(f)
    for u in users:
        if u.get('email')==email:
            u['resume'] = resume_text
            break
    else:
        users.append({"name":"", "email":email, "resume":resume_text})
    with open(USERS_FILE,'w') as f:
        json.dump(users,f,indent=2)
    skills = simple_skill_extractor(resume_text)
    matches = match_jobs(skills)
    return jsonify({"skills":skills,"matches":matches})

@app.route('/api/ats_score', methods=['POST'])
def ats_score():
    data = request.json or {}
    resume = data.get('resume','')
    job_id = data.get('job_id', None)
    if not resume:
        return jsonify({"error":"resume text required"}),400
    res = ats_score_resume(resume, job_id)
    return jsonify(res)

@app.route('/api/generate_resume', methods=['POST'])
def generate_resume():
    data = request.json or {}
    name = data.get('name','')
    email = data.get('email','')
    summary = data.get('summary','')
    skills = data.get('skills',[])
    education = data.get('education','')
    exp = data.get('experience','')
    # create a simple ATS-friendly text resume
    resume = f"Name: {name}\nEmail: {email}\n\nProfessional Summary:\n{summary}\n\nSkills:\n" + ", ".join(skills) + "\n\nExperience:\n" + exp + "\n\nEducation:\n" + education
    return jsonify({"resume_text":resume})

@app.route('/api/mock_questions', methods=['GET'])
def mock_questions():
    return jsonify(QUESTION_BANK)

@app.route('/api/submit_answer', methods=['POST'])
def submit_answer():
    data = request.json or {}
    qid = data.get('qid')
    answer = data.get('answer','')
    email = data.get('email','')
    if not qid or answer.strip()=='':
        return jsonify({"error":"qid and answer required"}),400
    score = score_answer(answer,qid)
    return jsonify(score)

@app.route('/api/career_chat', methods=['POST'])
def career_chat():
    data = request.json or {}
    msg = (data.get('message') or '').lower()
    if not msg:
        return jsonify({"reply":FAQ_RESPONSES['default']})
    for k in FAQ_RESPONSES:
        if k in msg:
            return jsonify({"reply":FAQ_RESPONSES[k]})
    return jsonify({"reply":FAQ_RESPONSES['default']})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
