"""
Expert System: Movie Recommendation for Cold-Start Users  (KRR project)
=======================================================================
Knowledge Representation used:
  1. FRAMES        - every movie is a frame with slots (title, genres, popularity, family_friendly)
  2. FACTS         - what we know about the user (age, how many movies rated, mood ...)
  3. RULES         - IF-THEN production rules (the expert knowledge)
Reasoning used:
  4. FORWARD CHAINING - keep firing rules until nothing new can be concluded
  5. EXPLANATION      - we print which rules fired and why each movie was chosen

Run:   python expert_system.py               (3 ready-made demo users)
       python expert_system.py --interactive (answer questions yourself)
"""
import sys

# ---------------------------------------------------------------------------
# 1. KNOWLEDGE BASE, PART A: movie FRAMES
#    popularity: high / medium / low / new  ("new" = a new movie with no ratings yet)
# ---------------------------------------------------------------------------
def movie(title, year, genres, popularity, family):
    return {"title": title, "year": year, "genres": genres, "popularity": popularity, "family_friendly": family}

MOVIES = [
    movie("Toy Story", 1995, ["Animation", "Comedy"], "high", True),
    movie("The Lion King", 1994, ["Animation", "Musical"], "high", True),
    movie("Finding Nemo", 2003, ["Animation", "Comedy"], "high", True),
    movie("Shrek", 2001, ["Animation", "Comedy"], "high", True),
    movie("Spirited Away", 2001, ["Animation", "Fantasy"], "medium", True),
    movie("Coco", 2017, ["Animation", "Musical"], "medium", True),
    movie("Home Alone", 1990, ["Comedy"], "high", True),
    movie("Groundhog Day", 1993, ["Comedy", "Romance"], "medium", True),
    movie("The Princess Bride", 1987, ["Adventure", "Comedy", "Romance"], "medium", True),
    movie("Back to the Future", 1985, ["Adventure", "Comedy", "Sci-Fi"], "high", True),
    movie("Star Wars", 1977, ["Action", "Adventure", "Sci-Fi"], "high", True),
    movie("The Hangover", 2009, ["Comedy"], "medium", False),
    movie("Pretty Woman", 1990, ["Comedy", "Romance"], "medium", False),
    movie("Titanic", 1997, ["Drama", "Romance"], "high", False),
    movie("The Notebook", 2004, ["Drama", "Romance"], "medium", False),
    movie("Forrest Gump", 1994, ["Comedy", "Drama", "Romance"], "high", False),
    movie("The Shawshank Redemption", 1994, ["Drama"], "high", False),
    movie("The Godfather", 1972, ["Crime", "Drama"], "high", False),
    movie("Die Hard", 1988, ["Action", "Thriller"], "high", False),
    movie("The Matrix", 1999, ["Action", "Sci-Fi"], "high", False),
    movie("Terminator 2", 1991, ["Action", "Sci-Fi"], "high", False),
    movie("Jurassic Park", 1993, ["Action", "Adventure", "Sci-Fi"], "high", False),
    movie("Inception", 2010, ["Action", "Sci-Fi", "Thriller"], "high", False),
    movie("Mad Max: Fury Road", 2015, ["Action", "Sci-Fi"], "medium", False),
    movie("The Silence of the Lambs", 1991, ["Horror", "Thriller"], "high", False),
    movie("Se7en", 1995, ["Crime", "Thriller"], "medium", False),
    movie("Psycho", 1960, ["Horror", "Thriller"], "medium", False),
    movie("Get Out", 2017, ["Horror", "Thriller"], "medium", False),
    # new movies: nobody has rated them yet (item cold start) -> judged by genre only
    movie("Inside Out 2", 2024, ["Animation", "Comedy"], "new", True),
    movie("Dune: Part Two", 2024, ["Action", "Sci-Fi"], "new", False),
]
ALL_GENRES = sorted({g for m in MOVIES for g in m["genres"]})
POPULARITY_POINTS = {"high": 3, "medium": 2, "low": 1, "new": 0}

# ---------------------------------------------------------------------------
# 2. KNOWLEDGE BASE, PART B: IF-THEN RULES
#    condition = (fact, operator, value)      operators: == != < <= > >= has
#    action    = (fact, value)                -> set a fact
#              = (fact, "add", value)         -> add a value to a list fact
# ---------------------------------------------------------------------------
class Rule:
    def __init__(self, name, if_, then, why):
        self.name, self.if_, self.then, self.why = name, if_, then, why

RULES = [
    # --- decide what kind of user this is (based on how many movies they rated) ---
    Rule("R1", [("ratings_count", "==", 0)], [("user_type", "new user")],
         "no ratings at all, so this is a brand-new (cold-start) user"),
    Rule("R2", [("ratings_count", ">=", 1), ("ratings_count", "<", 10)], [("user_type", "beginner")],
         "only a few ratings, so we know a little about the taste"),
    Rule("R3", [("ratings_count", ">=", 10)], [("user_type", "regular user")],
         "10 or more ratings, so the taste is clear"),
    # --- choose a strategy for each type of user ---
    Rule("R4", [("user_type", "==", "new user")],
         [("strategy", "popularity"), ("popularity_weight", 3), ("genre_weight", 1)],
         "with no history, trust what most people like"),
    Rule("R5", [("user_type", "==", "beginner")],
         [("strategy", "content"), ("popularity_weight", 1), ("genre_weight", 3)],
         "with a few ratings, match movie genres to the user's taste"),
    Rule("R6", [("user_type", "==", "regular user")],
         [("strategy", "taste matching"), ("popularity_weight", 1), ("genre_weight", 4)],
         "with many ratings, follow the user's taste strongly"),
    # --- safety rules for who is watching ---
    Rule("R7", [("age", "<", 13)], [("needs_family", True)], "children should only get family-friendly movies"),
    Rule("R8", [("wants_family", "==", True)], [("needs_family", True)], "the user asked for family-friendly movies"),
    # --- mood rules ---
    Rule("R9", [("mood", "==", "happy")], [("preferred_genres", "add", "Comedy")], "a happy mood suggests comedy"),
    Rule("R10", [("mood", "==", "excited")], [("preferred_genres", "add", "Action")], "an excited mood suggests action"),
    Rule("R11", [("mood", "==", "relaxed")], [("preferred_genres", "add", "Romance")], "a relaxed mood suggests romance"),
    Rule("R12", [("mood", "==", "thrilled")], [("preferred_genres", "add", "Thriller")], "wanting a thrill suggests thriller"),
]
# --- taste rules: one rule per genre, "if the user likes a genre, prefer it" ---
for i, g in enumerate(ALL_GENRES):
    RULES.append(Rule(f"T{i+1}", [("liked_genres", "has", g)], [("preferred_genres", "add", g)],
                      f"the user likes {g}"))

# ---------------------------------------------------------------------------
# 3. INFERENCE ENGINE: forward chaining
#    Look at all rules, fire the ones whose IF-part is true, add the new facts,
#    repeat until nothing changes. Each rule fires at most once.
# ---------------------------------------------------------------------------
def test(cond, facts):
    fact, op, value = cond
    if fact not in facts:
        return False
    f = facts[fact]
    return {"==": lambda: f == value, "!=": lambda: f != value, "<": lambda: f < value,
            "<=": lambda: f <= value, ">": lambda: f > value, ">=": lambda: f >= value,
            "has": lambda: value in f}[op]()

def forward_chain(facts):
    facts = {k: (list(v) if isinstance(v, list) else v) for k, v in facts.items()}
    facts.setdefault("preferred_genres", [])
    fired, changed = [], True
    while changed:
        changed = False
        for rule in RULES:
            if rule.name in [f["rule"] for f in fired]:
                continue
            if all(test(c, facts) for c in rule.if_):
                concluded = []
                for act in rule.then:
                    if len(act) == 3:                       # add to a list
                        if act[2] not in facts[act[0]]:
                            facts[act[0]].append(act[2])
                        concluded.append(f"{act[0]} + {act[2]}")
                    else:                                   # set a fact
                        facts[act[0]] = act[1]
                        concluded.append(f"{act[0]} = {act[1]}")
                fired.append({"rule": rule.name, "if": rule.if_, "then": concluded, "why": rule.why})
                changed = True
    return facts, fired

# ---------------------------------------------------------------------------
# 4. USE THE CONCLUSIONS TO PICK MOVIES (and explain each pick)
# ---------------------------------------------------------------------------
def recommend(facts, top_n=5):
    facts, fired = forward_chain(facts)
    pw, gw = facts.get("popularity_weight", 1), facts.get("genre_weight", 1)
    prefs, picks, blocked = facts["preferred_genres"], [], []
    for m in MOVIES:
        if facts.get("needs_family") and not m["family_friendly"]:
            blocked.append(m["title"]); continue
        matches = [g for g in m["genres"] if g in prefs]
        score = pw * POPULARITY_POINTS[m["popularity"]] + gw * len(matches)
        why = []
        if m["popularity"] == "high": why.append("very popular")
        elif m["popularity"] == "medium": why.append("liked by many")
        elif m["popularity"] == "new": why.append("new movie with no ratings yet, so judged by genre only")
        if matches: why.append("matches your taste in " + ", ".join(matches))
        picks.append({"title": f'{m["title"]} ({m["year"]})', "score": score, "why": "; ".join(why)})
    picks.sort(key=lambda p: (-p["score"], p["title"]))
    return {"facts": facts, "fired": fired, "picks": picks[:top_n], "blocked": blocked}

def show(result, name=""):
    f = result["facts"]
    print("=" * 70); print(f"USER: {name}"); print("=" * 70)
    print("Step 1 - Facts we were given:")
    for k in ("age", "ratings_count", "liked_genres", "mood", "wants_family"):
        if k in f: print(f"   {k} = {f[k]}")
    print("\nStep 2 - Rules that fired (forward chaining):")
    for i, r in enumerate(result["fired"], 1):
        cond = " AND ".join(f"{a} {o} {v}" for a, o, v in r["if"])
        print(f"   {i}. {r['rule']}: IF {cond}  THEN {', '.join(r['then'])}")
        print(f"        because {r['why']}")
    print("\nStep 3 - Conclusions:")
    for k in ("user_type", "strategy", "needs_family", "preferred_genres"):
        if k in f: print(f"   {k} = {f[k]}")
    print("\nStep 4 - Recommendations (with explanation):")
    for i, p in enumerate(result["picks"], 1):
        print(f"   {i}. {p['title']}  [score {p['score']}]  -> {p['why']}")
    if result["blocked"]:
        print(f"   (left out {len(result['blocked'])} movies that are not family-friendly)")
    print()

DEMOS = [
    ("Sam - brand new user, happy mood", {"age": 24, "ratings_count": 0, "mood": "happy"}),
    ("Priya - rated 4 movies, loves Sci-Fi and Action", {"age": 30, "ratings_count": 4, "liked_genres": ["Sci-Fi", "Action"]}),
    ("Leo - age 10, rated 12 movies, loves Animation", {"age": 10, "ratings_count": 12, "liked_genres": ["Animation"]}),
]

def interactive():
    print("Answer a few questions (press Enter to skip).")
    facts = {"age": int(input("Your age: ") or 25), "ratings_count": int(input("How many movies have you rated so far? ") or 0)}
    print("Genres:", ", ".join(ALL_GENRES))
    liked = [g.strip().title() for g in input("Genres you like (comma separated): ").split(",") if g.strip()]
    if liked: facts["liked_genres"] = liked
    mood = input("Mood (happy / excited / relaxed / thrilled): ").strip().lower()
    if mood: facts["mood"] = mood
    if input("Family-friendly only? (y/n): ").strip().lower() == "y": facts["wants_family"] = True
    show(recommend(facts), "you")

if __name__ == "__main__":
    if "--interactive" in sys.argv: interactive()
    else:
        for name, facts in DEMOS: show(recommend(facts), name)
