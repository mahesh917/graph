# TalentGraph — Expertise & Collaboration Discovery

A small web app for answering the question every growing company struggles with:
**"Who should I actually talk to?"**

Given a skill, a project, or a colleague's name, TalentGraph lets you explore who has
relevant expertise, who has worked with whom, who could mentor whom, and how any two
people in the org are connected — all backed by a graph database (CognoDB, Bolt/openCypher).

---

## 1. Why a graph database?

The domain is people, skills, projects and teams, and the *interesting* questions are
never "list all rows where X" — they're about **paths and neighborhoods**:

- "Who has React experience *and* has worked on a project with someone from the Payments team?"
  → a 3–4 hop traversal across `Person → Skill`, `Person → Project`, `Project → Team`.
- "What's the shortest chain of collaborators connecting Alice to Zoe?"
  → variable-length shortest path. In SQL this needs a recursive CTE over a self-referencing
  join table, with no natural bound on depth and poor performance as the org grows.
- "Which skills does this project need that nobody currently on the team has?"
  → a set difference across two different multi-hop patterns (`Project → Skill` required,
  `Project → Person → Skill` available).
- "Recommend a mentor" → someone with a *higher* skill level in a skill you want to grow,
  ideally already connected to you via a team or a shared project (graph proximity as a
  ranking signal — there's no clean relational equivalent without repeated self-joins).

In a relational schema this data model would need a `people` table, a `skills` table,
several many-to-many join tables (`person_skill`, `person_project`, `project_skill`,
`team_membership`), and *every* one of the questions above would require multi-way joins
that get worse as traversal depth grows. A graph database lets the schema mirror the
actual shape of the domain (people connect to things, and those things connect to other
people) and lets Cypher express "walk N hops and see who you find" directly, in one
readable query, with predictable performance regardless of hop count (index-free adjacency).

---

## 2. Data model

```
(:Person {id, name, title, location, bio})
(:Skill  {id, name, category})
(:Project {id, name, description, status})
(:Team   {id, name, department})

(:Person)-[:HAS_SKILL {level, years}]->(:Skill)
(:Person)-[:WORKED_ON {role, start_date, end_date}]->(:Project)
(:Person)-[:MEMBER_OF]->(:Team)
(:Person)-[:MENTORED {since}]->(:Person)
(:Project)-[:USES_SKILL]->(:Skill)
(:Project)-[:OWNED_BY]->(:Team)
```

```mermaid
graph LR
  P((Person)) -- HAS_SKILL --> S((Skill))
  P -- WORKED_ON --> PR((Project))
  P -- MEMBER_OF --> T((Team))
  P -- MENTORED --> P
  PR -- USES_SKILL --> S
  PR -- OWNED_BY --> T
```

Properties like `HAS_SKILL.level` (1–5) and `HAS_SKILL.years` carry the weight needed for
ranking experts; `WORKED_ON.role` and dates support "who worked together, and when."

---

## 3. Project structure

```
talent-graph/
├── app/
│   ├── main.py        # FastAPI app, routes, error handling
│   ├── config.py       # Settings read from environment (.env)
│   ├── db.py            # Neo4j driver wrapper, session management
│   ├── queries.py       # All Cypher, as parameterised functions — one place to read
│   ├── schemas.py       # Pydantic response shapes
│   └── seed.py            # Seed data + loader script
├── templates/               # Jinja2 + Bootstrap 5 templates
├── static/css/style.css
├── requirements.txt
├── .env.example
└── README.md
```

---

## 4. Set up CognoDB Cloud

1. Sign up at https://console.cognodb.com/signup (no credit card needed for the free tier).
2. Create a free **c0** instance, pick a region. It provisions in under a minute.
3. Copy the connection URI (`bolt+s://<instance-id>.databases.cognodb.cloud`) and the
   generated password for user `cognodb` .
4. Put those values in a `.env` file .

## 5. Run locally

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt

cp .env
# edit .env with your CognoDB URI / password

python -m app.seed          # loads sample people/skills/projects/teams
uvicorn app.main:app --reload
```

Visit http://localhost:8000

## 6. Main queries, explained

All queries live in `app/queries.py` and are called with parameters (never string-built
Cypher). The two worth highlighting:

**Shortest collaboration path** (`shortest_path_between`) — variable-length,
multi-hop, no fixed depth:

```cypher
MATCH p = shortestPath(
  (a:Person {id: $person_a})-[:WORKED_ON|MEMBER_OF|MENTORED*..8]-(b:Person {id: $person_b})
)
RETURN p
```

**Expert finder with project-adjacency ranking** (`find_experts`) — 2+ hop traversal that
also surfaces "second-degree" candidates who've worked alongside someone with the skill:

```cypher
MATCH (p:Person)-[hs:HAS_SKILL]->(s:Skill {name: $skill})
OPTIONAL MATCH (p)-[:WORKED_ON]->(pr:Project)<-[:WORKED_ON]-(colleague:Person)-[:HAS_SKILL]->(s)
RETURN p, hs.level AS level, hs.years AS years, count(DISTINCT colleague) AS peer_endorsements
ORDER BY level DESC, peer_endorsements DESC
```

**Skill gap for a project** (`skill_gap_for_project`) — set difference across two traversal
patterns, awkward in SQL without repeated self-joins:

```cypher
MATCH (pr:Project {id: $project_id})-[:USES_SKILL]->(needed:Skill)
OPTIONAL MATCH (pr)<-[:WORKED_ON]-(:Person)-[:HAS_SKILL]->(needed)
WITH needed, count(*) AS coverage
WHERE coverage = 0
RETURN needed.name AS missing_skill
```

## 7. Deploying

Any free tier works (Render, Railway, Fly.io). Example for Render:

1. Push this repo to GitHub.
2. New Web Service → connect repo → build command `pip install -r requirements.txt`,
   start command `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
3. Add `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD` as environment variables in the
   Render dashboard (never in the repo).

## 8. Screenshots

_(Add screenshots of the dashboard, expert finder, and connection path pages here after
running the app locally.)_

## 9. Error handling

If CognoDB is unreachable (wrong URI, expired free instance, network issue), the app
catches `ServiceUnavailable` / `AuthError` from the driver and renders a friendly
"database unavailable" state instead of a stack trace — see `app/db.py` and the
`except` blocks in `app/main.py`.
