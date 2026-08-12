"""
All Cypher lives here, as small parameterised functions. Every query takes a
Database instance and returns plain Python data (lists of dicts) so routes in
main.py never touch the driver directly.

No query in this file is built with string concatenation/formatting of
user input — all variables go through Cypher's `$parameter` placeholders.
"""
from .db import Database


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

def get_stats(db: Database) -> dict:
    query = """
    MATCH (p:Person) WITH count(p) AS people
    MATCH (s:Skill) WITH people, count(s) AS skills
    MATCH (pr:Project) WITH people, skills, count(pr) AS projects
    MATCH (t:Team) WITH people, skills, projects, count(t) AS teams
    RETURN people, skills, projects, teams
    """
    rows = db.run_read(query)
    return rows[0] if rows else {"people": 0, "skills": 0, "projects": 0, "teams": 0}


# ---------------------------------------------------------------------------
# People
# ---------------------------------------------------------------------------

def search_people(db: Database, q: str = "") -> list[dict]:
    query = """
    MATCH (p:Person)
    WHERE $q = "" OR toLower(p.name) CONTAINS toLower($q) OR toLower(p.title) CONTAINS toLower($q)
    OPTIONAL MATCH (p)-[:MEMBER_OF]->(t:Team)
    RETURN p.id AS id, p.name AS name, p.title AS title, p.location AS location, t.name AS team
    ORDER BY p.name
    """
    return db.run_read(query, q=q)


def get_person(db: Database, person_id: str) -> dict | None:
    query = """
    MATCH (p:Person {id: $person_id})
    OPTIONAL MATCH (p)-[:MEMBER_OF]->(t:Team)
    RETURN p.id AS id, p.name AS name, p.title AS title, p.location AS location,
           p.bio AS bio, t.name AS team, t.id AS team_id
    """
    rows = db.run_read(query, person_id=person_id)
    return rows[0] if rows else None


def get_person_skills(db: Database, person_id: str) -> list[dict]:
    query = """
    MATCH (p:Person {id: $person_id})-[hs:HAS_SKILL]->(s:Skill)
    RETURN s.id AS id, s.name AS name, s.category AS category, hs.level AS level, hs.years AS years
    ORDER BY hs.level DESC, s.name
    """
    return db.run_read(query, person_id=person_id)


def get_person_projects(db: Database, person_id: str) -> list[dict]:
    query = """
    MATCH (p:Person {id: $person_id})-[w:WORKED_ON]->(pr:Project)
    RETURN pr.id AS id, pr.name AS name, pr.status AS status, w.role AS role
    ORDER BY pr.name
    """
    return db.run_read(query, person_id=person_id)


def get_direct_collaborators(db: Database, person_id: str) -> list[dict]:
    """1-hop: people who worked on the same project."""
    query = """
    MATCH (p:Person {id: $person_id})-[:WORKED_ON]->(pr:Project)<-[:WORKED_ON]-(colleague:Person)
    WHERE colleague.id <> $person_id
    RETURN DISTINCT colleague.id AS id, colleague.name AS name, colleague.title AS title,
           collect(DISTINCT pr.name) AS shared_projects
    ORDER BY colleague.name
    """
    return db.run_read(query, person_id=person_id)


# ---------------------------------------------------------------------------
# Expert finder — multi-hop (2+) traversal with peer-endorsement ranking
# ---------------------------------------------------------------------------

def find_experts(db: Database, skill_name: str) -> list[dict]:
    """
    Finds people with a given skill, ranked by their own level/years, and
    boosted by how many project-colleagues of theirs also have that skill
    (a 3-hop signal: Person -> Project -> Colleague -> Skill).
    """
    query = """
    MATCH (p:Person)-[hs:HAS_SKILL]->(s:Skill {name: $skill_name})
    OPTIONAL MATCH (p)-[:WORKED_ON]->(pr:Project)<-[:WORKED_ON]-(colleague:Person)
                    -[:HAS_SKILL]->(s)
    WITH p, hs, count(DISTINCT colleague) AS peer_endorsements
    RETURN p.id AS id, p.name AS name, p.title AS title,
           hs.level AS level, hs.years AS years, peer_endorsements
    ORDER BY hs.level DESC, peer_endorsements DESC, hs.years DESC
    """
    return db.run_read(query, skill_name=skill_name)


def list_skills(db: Database) -> list[dict]:
    query = "MATCH (s:Skill) RETURN s.id AS id, s.name AS name, s.category AS category ORDER BY s.category, s.name"
    return db.run_read(query)


# ---------------------------------------------------------------------------
# Shortest path — variable-length multi-hop traversal
# ---------------------------------------------------------------------------

def shortest_path_between(db: Database, person_a: str, person_b: str) -> dict | None:
    query = """
    MATCH (a:Person {id: $person_a}), (b:Person {id: $person_b})
    MATCH path = shortestPath((a)-[:WORKED_ON|MEMBER_OF|MENTORED*..8]-(b))
    RETURN [n IN nodes(path) WHERE n:Person | n.name] AS people,
           [n IN nodes(path) WHERE n:Project | n.name] AS via_projects,
           [n IN nodes(path) WHERE n:Team | n.name] AS via_teams,
           length(path) AS hops
    """
    rows = db.run_read(query, person_a=person_a, person_b=person_b)
    return rows[0] if rows else None


# ---------------------------------------------------------------------------
# Skill gap analysis — set difference across two traversal patterns
# ---------------------------------------------------------------------------

def list_projects(db: Database) -> list[dict]:
    query = "MATCH (pr:Project) RETURN pr.id AS id, pr.name AS name, pr.status AS status ORDER BY pr.name"
    return db.run_read(query)


def get_project(db: Database, project_id: str) -> dict | None:
    query = """
    MATCH (pr:Project {id: $project_id})
    OPTIONAL MATCH (pr)-[:OWNED_BY]->(t:Team)
    RETURN pr.id AS id, pr.name AS name, pr.description AS description,
           pr.status AS status, t.name AS team
    """
    rows = db.run_read(query, project_id=project_id)
    return rows[0] if rows else None


def get_project_team(db: Database, project_id: str) -> list[dict]:
    query = """
    MATCH (pr:Project {id: $project_id})<-[w:WORKED_ON]-(p:Person)
    RETURN p.id AS id, p.name AS name, w.role AS role
    ORDER BY p.name
    """
    return db.run_read(query, project_id=project_id)


def skill_gap_for_project(db: Database, project_id: str) -> list[dict]:
    query = """
    MATCH (pr:Project {id: $project_id})-[:USES_SKILL]->(needed:Skill)
    OPTIONAL MATCH (pr)<-[:WORKED_ON]-(:Person)-[:HAS_SKILL]->(needed)
    WITH needed, count(*) AS coverage
    WHERE coverage = 0
    RETURN needed.id AS id, needed.name AS name, needed.category AS category
    ORDER BY needed.name
    """
    return db.run_read(query, project_id=project_id)


def get_project_required_skills(db: Database, project_id: str) -> list[dict]:
    query = """
    MATCH (pr:Project {id: $project_id})-[:USES_SKILL]->(s:Skill)
    RETURN s.id AS id, s.name AS name, s.category AS category
    ORDER BY s.name
    """
    return db.run_read(query, project_id=project_id)


# ---------------------------------------------------------------------------
# Mentor recommendation — multi-hop, ranked by graph proximity
# ---------------------------------------------------------------------------

def recommend_mentors(db: Database, person_id: str, skill_name: str) -> list[dict]:
    """
    People with a *higher* level in the given skill than the requester,
    ranked so that people already connected via a shared team or project
    (closer in the graph) are surfaced first.
    """
    query = """
    MATCH (me:Person {id: $person_id})
    OPTIONAL MATCH (me)-[my_hs:HAS_SKILL]->(:Skill {name: $skill_name})
    WITH me, coalesce(my_hs.level, 0) AS my_level
    MATCH (mentor:Person)-[hs:HAS_SKILL]->(s:Skill {name: $skill_name})
    WHERE mentor.id <> me.id AND hs.level > my_level
    WITH me, mentor, hs,
         CASE WHEN (me)-[:MEMBER_OF]->(:Team)<-[:MEMBER_OF]-(mentor) THEN 1 ELSE 0 END AS same_team,
         CASE WHEN (me)-[:WORKED_ON]->(:Project)<-[:WORKED_ON]-(mentor) THEN 1 ELSE 0 END AS shared_project
    RETURN mentor.id AS id, mentor.name AS name, mentor.title AS title,
           hs.level AS level, hs.years AS years, same_team, shared_project
    ORDER BY (same_team + shared_project) DESC, hs.level DESC
    LIMIT 10
    """
    return db.run_read(query, person_id=person_id, skill_name=skill_name)
