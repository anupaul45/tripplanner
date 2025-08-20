from flask import Flask, render_template, request, redirect, url_for, session, jsonify
import os, json
import google.generativeai as genai
from dotenv import load_dotenv

app = Flask(__name__)
app.secret_key = "supersecretkey"  # Change for production

# --- Load Gemini API Key ---
load_dotenv()
genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))

# --- File Paths ---
USER_FILE = "data/users.json"
DEST_FILE = "data/destinations.json"

# --- Helper Functions ---
def ensure_files():
    if not os.path.exists("data"):
        os.makedirs("data")
    if not os.path.exists(USER_FILE):
        with open(USER_FILE, "w", encoding="utf-8") as f:
            json.dump([], f)
    if not os.path.exists(DEST_FILE):
        with open(DEST_FILE, "w", encoding="utf-8") as f:
            json.dump({"Religious": [], "Couple": [], "Family": [], "Adventure": []}, f)

def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

def generate_ai_response(prompt, json_output=False, default=None):
    """Central AI call with safe fallback."""
    try:
        model = genai.GenerativeModel("gemini-1.5-flash")
        response = model.generate_content(prompt)
        text = response.candidates[0].content.parts[0].text.strip()

        if json_output:
            try:
                return json.loads(text)
            except:
                print("AI JSON Parse Error, fallback used")
                return default or []
        return text
    except Exception as e:
        print("Gemini AI Error:", e)
        return default or "Service temporarily unavailable."

ensure_files()

# --- Routes ---
@app.route("/")
def index():
    return render_template("index.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        new_user = {
            "username": request.form["username"],
            "password": request.form["password"],
            "email": request.form["email"],
            "state": request.form["state"],
            "address": request.form["address"],
            "culture": request.form["culture"],
            "travel_type": request.form["travel_type"],
            "budget": request.form["budget"]
        }
        users = load_json(USER_FILE)
        users.append(new_user)
        save_json(USER_FILE, users)
        return redirect(url_for("login"))
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        users = load_json(USER_FILE)
        for u in users:
            if u["username"] == username and u["password"] == password:
                session["user"] = username
                session["travel_type"] = u.get("travel_type", "Religious")
                return redirect(url_for("dashboard"))
        return "Invalid credentials. <a href='/login'>Try again</a>"
    return render_template("login.html")

@app.route("/dashboard")
def dashboard():
    if "user" not in session:
        return redirect(url_for("login"))
    return render_template("dashboard.html")

# --- API Endpoints ---
@app.route("/get_user_dashboard")
def get_user_dashboard():
    if "user" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    username = session["user"]
    users = load_json(USER_FILE)
    user = next((u for u in users if u["username"] == username), None)
    if not user:
        return jsonify({"error": "User not found"}), 404

    all_destinations = load_json(DEST_FILE)
    trip_type = user.get("travel_type", "Religious")
    user_budget = user.get("budget", "Economy")
    user_culture = user.get("culture", "Mixed")

    # Filter destinations by user preferences
    recommendations = [
        d for d in all_destinations.get(trip_type, [])
        if (d.get("budget", user_budget) == user_budget) and (d.get("culture", user_culture) == user_culture)
    ] or all_destinations.get(trip_type, [])

    return jsonify({
        "username": username,
        "travel_type": trip_type,
        "budget": user_budget,
        "culture": user_culture,
        "recommendations": recommendations
    })

@app.route("/get_travel_tips")
def get_travel_tips():
    trip_type = request.args.get("type", session.get("travel_type", "Religious"))
    tips = generate_ai_response(
        f"Provide 3 short travel tips (20 words each) for a {trip_type} trip, each time unique, every new point from new line",
        default="Stay hydrated. Keep essentials handy. Explore local culture!"
    )
    return jsonify({"message": tips})

@app.route("/ask_ai")
def ask_ai():
    question = request.args.get("question", "")
    if not question:
        return jsonify({"answer": "Please ask something!"})

    answer = generate_ai_response(
        f"Answer concisely (50 words max): {question}",
        default="I'm unable to respond right now."
    )
    return jsonify({"answer": answer})

@app.route("/get_suggestions")
def get_suggestions():
    trip_type = request.args.get("type", session.get("travel_type", "Religious"))
    all_destinations = load_json(DEST_FILE)
    static_suggestions = all_destinations.get(trip_type, [])

    ai_suggestions = generate_ai_response(
        f"Suggest 2 unique {trip_type} travel destinations (worldwide, not India). "
        "Return JSON array: name, description, image='default.jpg'. Descriptions <30 words.",
        json_output=True,
        default=[]
    )
    return jsonify(static_suggestions + ai_suggestions)

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

if __name__ == "__main__":
    app.run(debug=True)
