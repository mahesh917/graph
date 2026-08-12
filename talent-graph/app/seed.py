"""
Loads realistic sample data into CognoDB: people, skills, projects, teams,
and the relationships between them.

Run with:  python -m app.seed
All Cypher here uses UNWIND + parameters — no string-built queries.
"""
import random

from .db import db, DatabaseUnavailable

random.seed(42)

TEAMS = [
    {"id": "team-platform", "name": "Platform", "department": "Engineering"},
    {"id": "team-payments", "name": "Payments", "department": "Engineering"},
    {"id": "team-growth", "name": "Growth", "department": "Product"},
    {"id": "team-data", "name": "Data & ML", "department": "Engineering"},
    {"id": "team-design", "name": "Design", "department": "Product"},
]

SKILLS = [
    {"id": "sk-python", "name": "Python", "category": "Language"},
    {"id": "sk-js", "name": "JavaScript", "category": "Language"},
    {"id": "sk-react", "name": "React", "category": "Frontend"},
    {"id": "sk-fastapi", "name": "FastAPI", "category": "Backend"},
    {"id": "sk-neo4j", "name": "Graph Databases", "category": "Data"},
    {"id": "sk-sql", "name": "SQL", "category": "Data"},
    {"id": "sk-ml", "name": "Machine Learning", "category": "Data"},
    {"id": "sk-devops", "name": "DevOps", "category": "Infrastructure"},
    {"id": "sk-uiux", "name": "UI/UX Design", "category": "Design"},
    {"id": "sk-payments", "name": "Payment Systems", "category": "Domain"},
    {"id": "sk-security", "name": "Security", "category": "Infrastructure"},
    {"id": "sk-mgmt", "name": "People Management", "category": "Leadership"},
]

FIRST_NAMES = ["Ava", "Liam", "Maya", "Noah", "Priya", "Ethan", "Zoe", "Mateo",
               "Sofia", "Kai", "Elena", "Omar", "Ruth", "Diego", "Grace", "Ken",
               "Nina", "Leo", "Isla", "Arjun", "Clara", "Felix", "Amara", "Jonas",
               "Tara", "Victor", "Yuki", "Sana", "Marcus", "Ines"]
LAST_NAMES = ["Chen", "Okafor", "Silva", "Novak", "Patel", "Rossi", "Kim", "Dubois",
              "Larsen", "Haddad", "Ivanov", "Cruz", "Nakamura", "Weber", "Adeyemi"]

TITLES = ["Software Engineer", "Senior Software Engineer", "Staff Engineer",
          "Product Designer", "Data Scientist", "Engineering Manager",
          "DevOps Engineer", "Frontend Engineer", "Backend Engineer"]

LOCATIONS = ["Remote", "New York", "Berlin", "Bengaluru", "London", "Toronto"]

PROJECTS = [
    {"id": "pr-checkout", "name": "Checkout Revamp", "description": "Rebuild the checkout flow for lower drop-off.",
     "status": "active", "team": "team-payments", "skills": ["sk-payments", "sk-react", "sk-security"]},
    {"id": "pr-graphapi", "name": "Internal Graph API", "description": "Expose org data as a graph API for internal tools.",
     "status": "active", "team": "team-platform", "skills": ["sk-neo4j", "sk-fastapi", "sk-python"]},
    {"id": "pr-recsys", "name": "Recommendation Engine", "description": "Personalised recommendations for the homepage.",
     "status": "active", "team": "team-data", "skills": ["sk-ml", "sk-python", "sk-sql"]},
    {"id": "pr-onboarding", "name": "Self-serve Onboarding", "description": "Reduce time-to-value for new signups.",
     "status": "completed", "team": "team-growth", "skills": ["sk-react", "sk-uiux", "sk-js"]},
    {"id": "pr-infra", "name": "CI/CD Overhaul", "description": "Faster, more reliable deploy pipeline.",
     "status": "completed", "team": "team-platform", "skills": ["sk-devops", "sk-security"]},
    {"id": "pr-fraud", "name": "Fraud Detection", "description": "Real-time fraud scoring for transactions.",
     "status": "active", "team": "team-payments", "skills": ["sk-ml", "sk-payments", "sk-python"]},
    {"id": "pr-designsystem", "name": "Design System v2", "description": "Unified component library across products.",
     "status": "active", "team": "team-design", "skills": ["sk-uiux", "sk-react"]},
    {"id": "pr-dataplatform", "name": "Data Platform Migration", "description": "Move analytics to a new warehouse.",
     "status": "active", "team": "team-data", "skills": ["sk-sql", "sk-devops"]},
]

PEOPLE_COUNT = 32


def build_people():
    people = []
    used_names = set()
    for i in range(PEOPLE_COUNT):
        while True:
            name = f"{random.choice(FIRST_NAMES)} {random.choice(LAST_NAMES)}"
            if name not in used_names:
                used_names.add(name)
                break
        people.append({
            "id": f"p-{i+1:03d}",
            "name": name,
            "title": random.choice(TITLES),
            "location": random.choice(LOCATIONS),
            "bio": f"{name.split()[0]} has been building software for {random.randint(2, 15)} years.",
            "team": random.choice(TEAMS)["id"],
        })
    return people


def build_relationships(people):
    has_skill = []
    for person in people:
        n_skills = random.randint(2, 5)
        for skill in random.sample(SKILLS, n_skills):
            has_skill.append({
                "person_id": person["id"],
                "skill_id": skill["id"],
                "level": random.randint(1, 5),
                "years": random.randint(1, 10),
            })

    worked_on = []
    for project in PROJECTS:
        team_people = [p for p in people if p["team"] == project["team"]]
        pool = team_people if len(team_people) >= 3 else people
        n_members = min(len(pool), random.randint(3, 6))
        for person in random.sample(pool, n_members):
            worked_on.append({
                "person_id": person["id"],
                "project_id": project["id"],
                "role": random.choice(["Contributor", "Lead", "Reviewer"]),
                "start_date": "2024-01-01",
                "end_date": "2024-06-01" if project["status"] == "completed" else None,
            })

    mentored = []
    seniors = [p for p in people if p["title"] in ("Staff Engineer", "Senior Software Engineer", "Engineering Manager")]
    juniors = [p for p in people if p not in seniors]
    for junior in random.sample(juniors, min(8, len(juniors))):
        mentor = random.choice(seniors)
        if mentor["id"] != junior["id"]:
            mentored.append({"mentor_id": mentor["id"], "mentee_id": junior["id"], "since": "2024-03-01"})

    return has_skill, worked_on, mentored


def seed():
    people = build_people()
    has_skill, worked_on, mentored = build_relationships(people)

    # Constraints for fast lookups by id (idempotent — safe to re-run)
    for label, prop in [("Person", "id"), ("Skill", "id"), ("Project", "id"), ("Team", "id")]:
        db.run_write(f"CREATE CONSTRAINT IF NOT EXISTS FOR (n:{label}) REQUIRE n.{prop} IS UNIQUE")

    # Clear existing sample data (idempotent re-seed)
    db.run_write("MATCH (n) WHERE n:Person OR n:Skill OR n:Project OR n:Team DETACH DELETE n")

    db.run_write(
        "UNWIND $rows AS row CREATE (t:Team {id: row.id, name: row.name, department: row.department})",
        rows=TEAMS,
    )
    db.run_write(
        "UNWIND $rows AS row CREATE (s:Skill {id: row.id, name: row.name, category: row.category})",
        rows=SKILLS,
    )
    db.run_write(
        """UNWIND $rows AS row
           CREATE (p:Person {id: row.id, name: row.name, title: row.title,
                              location: row.location, bio: row.bio})""",
        rows=people,
    )
    db.run_write(
        """UNWIND $rows AS row
           MATCH (p:Person {id: row.id}), (t:Team {id: row.team})
           CREATE (p)-[:MEMBER_OF]->(t)""",
        rows=people,
    )
    db.run_write(
        """UNWIND $rows AS row
           CREATE (pr:Project {id: row.id, name: row.name, description: row.description, status: row.status})""",
        rows=PROJECTS,
    )
    db.run_write(
        """UNWIND $rows AS row
           MATCH (pr:Project {id: row.id}), (t:Team {id: row.team})
           CREATE (pr)-[:OWNED_BY]->(t)""",
        rows=PROJECTS,
    )
    for project in PROJECTS:
        db.run_write(
            """UNWIND $skill_ids AS sid
               MATCH (pr:Project {id: $pid}), (s:Skill {id: sid})
               CREATE (pr)-[:USES_SKILL]->(s)""",
            pid=project["id"], skill_ids=project["skills"],
        )
    db.run_write(
        """UNWIND $rows AS row
           MATCH (p:Person {id: row.person_id}), (s:Skill {id: row.skill_id})
           CREATE (p)-[:HAS_SKILL {level: row.level, years: row.years}]->(s)""",
        rows=has_skill,
    )
    db.run_write(
        """UNWIND $rows AS row
           MATCH (p:Person {id: row.person_id}), (pr:Project {id: row.project_id})
           CREATE (p)-[:WORKED_ON {role: row.role, start_date: row.start_date, end_date: row.end_date}]->(pr)""",
        rows=worked_on,
    )
    db.run_write(
        """UNWIND $rows AS row
           MATCH (mentor:Person {id: row.mentor_id}), (mentee:Person {id: row.mentee_id})
           CREATE (mentor)-[:MENTORED {since: row.since}]->(mentee)""",
        rows=mentored,
    )

    print(f"Seeded {len(people)} people, {len(SKILLS)} skills, {len(PROJECTS)} projects, "
          f"{len(TEAMS)} teams, {len(has_skill)} HAS_SKILL, {len(worked_on)} WORKED_ON, "
          f"{len(mentored)} MENTORED relationships.")


if __name__ == "__main__":
    try:
        seed()
    except DatabaseUnavailable as exc:
        print(f"Could not connect to CognoDB: {exc}")
        print("Check NEO4J_URI / NEO4J_USER / NEO4J_PASSWORD in your .env file.")
    finally:
        db.close()
