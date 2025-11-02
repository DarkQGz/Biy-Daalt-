from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from neo4j import GraphDatabase

app = Flask(__name__)
app.secret_key = "your_secret_key_here"

# Neo4j connection
uri = "bolt://localhost:7687"
username = "neo4j"
password = "12345678"
driver = GraphDatabase.driver(uri, auth=(username, password))

# Helper to run queries
def run_query(query, parameters=None):
    with driver.session() as session:
        result = session.run(query, parameters or {})
        return [record.data() for record in result]

# ===========================
# Home page - latest 10 movies
# ===========================
@app.route("/")
def home():
    movies = run_query("""
        MATCH (m:Movie)
        RETURN id(m) AS id, m.title AS title, m.year AS year, m.image AS image
        LIMIT 10
    """)
    return render_template("index.html", movies=movies, current_user=session.get("user"))

# ===========================
# Movies list & search
# ===========================
@app.route("/movies")
def movies():
    title = request.args.get("title", "").strip()
    year = request.args.get("year", "").strip()

    query_params = {}
    conditions = []

    if title:
        conditions.append("toLower(m.title) CONTAINS toLower($title)")
        query_params["title"] = title

    if year:
        try:
            query_params["year"] = int(year)  # Convert input to integer
            conditions.append("m.year = $year")
        except ValueError:
            flash("Жил зөв оруулна уу (жишээ: 2012).", "danger")
            return redirect(url_for("movies"))

    if conditions:
        query = f"""
            MATCH (m:Movie)
            WHERE {' AND '.join(conditions)}
            RETURN id(m) AS id, m.title AS title, m.year AS year, m.image AS image
        """
    else:
        query = """
            MATCH (m:Movie)
            RETURN id(m) AS id, m.title AS title, m.year AS year, m.image AS image
            LIMIT 50
        """

    movies_list = run_query(query, query_params)

    if not movies_list:
        flash("Кино олдсонгүй.", "warning")

    return render_template("movies.html", movies=movies_list, current_user=session.get("user"))

# ===========================
# Movie detail
# ===========================
@app.route("/movie/<int:movie_id>")
def movie_detail(movie_id):
    query = """
        MATCH (m:Movie)
        WHERE id(m) = $movie_id
        OPTIONAL MATCH (m)<-[r:ACTED_IN|DIRECTED|WROTE|PRODUCED]-(p:Person)
        OPTIONAL MATCH (m)<-[rev:REVIEWED]-(u:Person)
        RETURN m.id AS id, m.title AS title, m.year AS year, m.image AS image, m.description AS description,
               collect(DISTINCT {name: p.name, id: id(p), role: type(r)}) AS team,
               collect(DISTINCT {user_name: u.name, rating: rev.rating, summary: rev.summary}) AS reviews
    """
    result = run_query(query, {"movie_id": movie_id})
    movie = result[0] if result else None
    if not movie:
        return "Movie not found", 404

    # Prepare cast/crew grouped by role
    cast_crew = {}
    for member in movie.get('team', []):
        role = member['role']
        cast_crew.setdefault(role, []).append({'name': member['name'], 'id': member['id']})

    # Reviews
    reviews = movie.get('reviews', [])
    avg_rating = None
    if reviews:
        valid_ratings = [r['rating'] for r in reviews if r['rating'] is not None]
        if valid_ratings:
            avg_rating = round(sum(valid_ratings)/len(valid_ratings), 1)

    return render_template(
        "movie_detail.html",
        movie=movie,
        cast_crew=cast_crew,
        reviews=reviews,
        avg_rating=avg_rating,
        current_user=session.get("user")
    )

@app.route("/movie/<int:movie_id>/review", methods=["POST"])
def add_review(movie_id):
    if "user" not in session:
        flash("Сэтгэгдэл бичихийн тулд нэвтэрнэ үү.", "danger")
        return redirect(url_for("login"))

    summary = request.form.get("summary")
    rating = request.form.get("rating")

    if not summary or not rating:
        flash("Сэтгэгдэл болон үнэлгээ оруулна уу.", "danger")
        return redirect(url_for("movie_detail", movie_id=movie_id))

    query = """
        MATCH (m:Movie), (u:Person {name: $user_name})
        WHERE id(m) = $movie_id
        CREATE (u)-[:REVIEWED {summary: $summary, rating: $rating}]->(m)
    """
    run_query(query, {
        "user_name": session["user"],
        "movie_id": movie_id,
        "summary": summary,
        "rating": int(rating)
    })
    flash("Сэтгэгдэл амжилттай нэмэгдлээ.", "success")
    return redirect(url_for("movie_detail", movie_id=movie_id))


# ===========================
# People by role & search
# ===========================
@app.route("/people/<role>")
def people(role):
    search = request.args.get("search", "")
    role_map = {"Actor": "ACTED_IN", "Director": "DIRECTED", "Writer": "WROTE", "Producer": "PRODUCED"}
    relation = role_map.get(role, "")

    if search:
        query = f"""
            MATCH (p:Person)-[:{relation}]->()
            WHERE toLower(p.name) CONTAINS toLower($search)
            RETURN DISTINCT id(p) AS id, p.name AS name, p.birth_year AS birth_year, p.image AS image
            ORDER BY p.name
        """
        people_list = run_query(query, {"search": search})
    else:
        query = f"""
            MATCH (p:Person)-[:{relation}]->()
            RETURN DISTINCT id(p) AS id, p.name AS name, p.birth_year AS birth_year, p.image AS image
            ORDER BY p.name
        """
        people_list = run_query(query)

    return render_template("people.html", people=people_list, role=role)

# ===========================
# Person detail
# ===========================
@app.route("/person/<int:id>")
def person_detail(id):
    query = """
        MATCH (p:Person)
        WHERE id(p) = $id
        OPTIONAL MATCH (p)-[:ACTED_IN|DIRECTED|WROTE|PRODUCED]->(m:Movie)
        RETURN id(p) AS id, p.name AS name, p.birth_year AS birth_year, p.image AS image,
               collect(DISTINCT {id: id(m), title: m.title, year: m.year}) AS movies
    """
    result = run_query(query, {"id": id})
    person = result[0] if result else None
    if not person:
        return "Person not found", 404

    # Sort movies by year
    person['movies'].sort(key=lambda x: x['year'] or 0)
    return render_template("person_detail.html", person=person)

# ===========================
# Register
# ===========================
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        hashed_pw = generate_password_hash(password)

        existing = run_query("MATCH (u:User {username:$username}) RETURN u", {"username": username})
        if existing:
            flash("Username already exists!", "danger")
            return redirect(url_for("register"))

        run_query("CREATE (u:User {username:$username, password:$password})", {"username": username, "password": hashed_pw})
        flash("Registration successful! Please login.", "success")
        return redirect(url_for("login"))
    return render_template("register.html")

# ===========================
# Login
# ===========================
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        user = run_query("MATCH (u:User {username:$username}) RETURN u.password AS password", {"username": username})
        if user and check_password_hash(user[0]["password"], password):
            session["user"] = username
            flash("Login successful!", "success")
            return redirect(url_for("home"))
        flash("Invalid credentials!", "danger")
        return redirect(url_for("login"))
    return render_template("login.html")

# ===========================
# Logout
# ===========================
@app.route("/logout")
def logout():
    session.pop("user", None)
    flash("Logged out successfully.", "success")
    return redirect(url_for("home"))

# ===========================
# Add Movie
# ===========================
@app.route("/add_movie", methods=["GET", "POST"])
def add_movie():
    if request.method == "POST":
        title = request.form["title"]
        year = int(request.form["year"])
        image = request.form.get("image", "")
        description = request.form.get("description", "")

        query = "CREATE (m:Movie {title:$title, year:$year, image:$image, description:$description})"
        run_query(query, {"title": title, "year": year, "image": image, "description": description})
        return redirect(url_for("movies"))
    return render_template("add_movie.html")

# ===========================
# Add Person
# ===========================
@app.route("/add_person", methods=["GET", "POST"])
def add_person():
    if request.method == "POST":
        name = request.form["name"]
        birth_year = request.form.get("birth_year", None)
        image = request.form.get("image", "")

        query = "CREATE (p:Person {name:$name, birth_year:$birth_year, image:$image})"
        run_query(query, {"name": name, "birth_year": int(birth_year) if birth_year else None, "image": image})
        return redirect(url_for("people", role="Actor"))
    return render_template("add_person.html")

# ===========================
# Run app
# ===========================
if __name__ == "__main__":
    app.run(debug=True)
