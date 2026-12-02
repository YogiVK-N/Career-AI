"""Skill taxonomy, role requirements, and extraction. Pure Python, deterministic."""
import re
from functools import lru_cache

# canonical name -> (category, [aliases]). Matching is case-insensitive on word boundaries.
TAXONOMY: dict[str, tuple[str, list[str]]] = {
    # languages
    "Python": ("Language", ["python3"]),
    "Java": ("Language", []),
    "JavaScript": ("Language", ["js", "ecmascript", "es6"]),
    "TypeScript": ("Language", ["ts"]),
    "C++": ("Language", ["cpp"]),
    "C": ("Language", []),
    "C#": ("Language", ["csharp"]),
    "Go": ("Language", ["golang"]),
    "Rust": ("Language", []),
    "Kotlin": ("Language", []),
    "Swift": ("Language", []),
    "PHP": ("Language", []),
    "Ruby": ("Language", []),
    "R": ("Language", []),
    "SQL": ("Language", ["t-sql", "pl/sql"]),
    "Bash": ("Language", ["shell scripting", "shell"]),
    "HTML": ("Frontend", ["html5"]),
    "CSS": ("Frontend", ["css3"]),
    # frontend
    "React": ("Frontend", ["react.js", "reactjs"]),
    "Next.js": ("Frontend", ["nextjs"]),
    "Vue": ("Frontend", ["vue.js", "vuejs"]),
    "Angular": ("Frontend", ["angularjs"]),
    "Tailwind CSS": ("Frontend", ["tailwind"]),
    "Redux": ("Frontend", []),
    "Bootstrap": ("Frontend", []),
    # backend
    "Node.js": ("Backend", ["nodejs", "node"]),
    "Express": ("Backend", ["express.js", "expressjs"]),
    "FastAPI": ("Backend", []),
    "Django": ("Backend", []),
    "Flask": ("Backend", []),
    "Spring Boot": ("Backend", ["spring", "springboot"]),
    ".NET": ("Backend", ["dotnet", "asp.net"]),
    "REST APIs": ("Backend", ["rest api", "restful", "rest apis", "rest"]),
    "GraphQL": ("Backend", []),
    "Microservices": ("Backend", ["microservice"]),
    # databases
    "PostgreSQL": ("Database", ["postgres"]),
    "MySQL": ("Database", []),
    "MongoDB": ("Database", ["mongo"]),
    "Redis": ("Database", []),
    "SQLite": ("Database", []),
    "SQLAlchemy": ("Database", []),
    "Elasticsearch": ("Database", []),
    # devops / cloud
    "Docker": ("DevOps", []),
    "Kubernetes": ("DevOps", ["k8s"]),
    "Git": ("DevOps", []),
    "GitHub": ("DevOps", []),
    "CI/CD": ("DevOps", ["cicd", "continuous integration", "github actions", "jenkins"]),
    "Linux": ("DevOps", []),
    "Terraform": ("DevOps", []),
    "AWS": ("Cloud", ["amazon web services", "ec2", "s3 bucket"]),
    "Azure": ("Cloud", []),
    "GCP": ("Cloud", ["google cloud"]),
    # data / ml
    "Machine Learning": ("AI/ML", ["ml"]),
    "Deep Learning": ("AI/ML", []),
    "NLP": ("AI/ML", ["natural language processing"]),
    "Computer Vision": ("AI/ML", ["opencv"]),
    "TensorFlow": ("AI/ML", []),
    "PyTorch": ("AI/ML", []),
    "scikit-learn": ("AI/ML", ["sklearn"]),
    "Pandas": ("Data", []),
    "NumPy": ("Data", []),
    "Matplotlib": ("Data", []),
    "Power BI": ("Data", ["powerbi"]),
    "Tableau": ("Data", []),
    "Excel": ("Data", []),
    "Data Analysis": ("Data", ["data analytics", "data analyst"]),
    "Statistics": ("Data", ["statistical"]),
    "Spark": ("Data", ["pyspark", "apache spark"]),
    "LangChain": ("AI/ML", []),
    "LangGraph": ("AI/ML", []),
    "LLM": ("AI/ML", ["llms", "large language models", "generative ai", "genai"]),
    "RAG": ("AI/ML", ["retrieval augmented generation", "retrieval-augmented generation"]),
    "spaCy": ("AI/ML", []),
    "Hugging Face": ("AI/ML", ["transformers", "huggingface"]),
    "Prompt Engineering": ("AI/ML", []),
    # testing / process
    "Unit Testing": ("Testing", ["pytest", "junit", "jest", "unittest"]),
    "Selenium": ("Testing", []),
    "Playwright": ("Testing", []),
    "Postman": ("Testing", []),
    "Agile": ("Process", ["scrum", "kanban"]),
    "Jira": ("Process", []),
    # CS fundamentals
    "Data Structures": ("CS Fundamentals", ["data structures and algorithms", "dsa"]),
    "Algorithms": ("CS Fundamentals", []),
    "System Design": ("CS Fundamentals", []),
    "OOP": ("CS Fundamentals", ["object oriented", "object-oriented"]),
    "Operating Systems": ("CS Fundamentals", []),
    "Computer Networks": ("CS Fundamentals", ["networking"]),
    "DBMS": ("CS Fundamentals", ["database management"]),
    "Cybersecurity": ("Security", ["security", "owasp"]),
    # mobile
    "Android": ("Mobile", []),
    "iOS": ("Mobile", []),
    "Flutter": ("Mobile", []),
    "React Native": ("Mobile", []),
}

SOFT_SKILLS: dict[str, list[str]] = {
    "Communication": ["communication", "presentation", "public speaking"],
    "Teamwork": ["teamwork", "collaboration", "team player", "cross-functional"],
    "Leadership": ["leadership", "led a team", "team lead", "mentored"],
    "Problem Solving": ["problem solving", "problem-solving", "analytical"],
    "Time Management": ["time management", "prioritization", "deadline"],
    "Adaptability": ["adaptability", "fast learner", "quick learner"],
    "Critical Thinking": ["critical thinking"],
}

# role -> (required, nice_to_have). Used when the user targets a role without a pasted JD.
ROLES: dict[str, tuple[list[str], list[str]]] = {
    "Backend Developer": (
        ["Python", "SQL", "REST APIs", "Git", "Docker", "Data Structures", "PostgreSQL"],
        ["FastAPI", "Django", "Redis", "AWS", "CI/CD", "System Design", "Unit Testing"],
    ),
    "Frontend Developer": (
        ["JavaScript", "HTML", "CSS", "React", "Git", "REST APIs"],
        ["TypeScript", "Tailwind CSS", "Next.js", "Redux", "Unit Testing"],
    ),
    "Full Stack Developer": (
        ["JavaScript", "React", "Node.js", "SQL", "REST APIs", "Git", "HTML", "CSS"],
        ["TypeScript", "Docker", "MongoDB", "PostgreSQL", "AWS", "CI/CD"],
    ),
    "Data Scientist": (
        ["Python", "Pandas", "NumPy", "Machine Learning", "Statistics", "SQL", "scikit-learn"],
        ["Deep Learning", "PyTorch", "TensorFlow", "Matplotlib", "Spark", "NLP"],
    ),
    "Data Analyst": (
        ["SQL", "Excel", "Python", "Data Analysis", "Statistics"],
        ["Power BI", "Tableau", "Pandas", "Matplotlib"],
    ),
    "Machine Learning Engineer": (
        ["Python", "Machine Learning", "Deep Learning", "PyTorch", "scikit-learn", "Git", "Docker"],
        ["TensorFlow", "NLP", "Computer Vision", "AWS", "Kubernetes", "CI/CD"],
    ),
    "AI Engineer": (
        ["Python", "LLM", "LangChain", "REST APIs", "Prompt Engineering", "RAG", "Git"],
        ["LangGraph", "FastAPI", "Docker", "Hugging Face", "NLP", "PostgreSQL"],
    ),
    "DevOps Engineer": (
        ["Linux", "Docker", "Kubernetes", "CI/CD", "Git", "AWS", "Bash"],
        ["Terraform", "Python", "Azure", "GCP"],
    ),
    "Software Engineer": (
        ["Data Structures", "Algorithms", "OOP", "Git", "SQL", "Java"],
        ["Python", "System Design", "Docker", "REST APIs", "Unit Testing"],
    ),
    "QA / Test Automation Engineer": (
        ["Selenium", "Unit Testing", "Python", "Git", "Postman", "Agile"],
        ["Playwright", "CI/CD", "Java", "SQL", "Docker"],
    ),
}

# Official / well-known documentation. Used for the learning-resource recommendations.
RESOURCES: dict[str, list[tuple[str, str]]] = {
    "Python": [("Python Official Tutorial", "https://docs.python.org/3/tutorial/")],
    "JavaScript": [("MDN JavaScript Guide", "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide")],
    "TypeScript": [("TypeScript Handbook", "https://www.typescriptlang.org/docs/handbook/intro.html")],
    "HTML": [("MDN Learn HTML", "https://developer.mozilla.org/en-US/docs/Learn/HTML")],
    "CSS": [("MDN Learn CSS", "https://developer.mozilla.org/en-US/docs/Learn/CSS")],
    "React": [("React Docs (Learn)", "https://react.dev/learn")],
    "Next.js": [("Next.js Docs", "https://nextjs.org/docs")],
    "Tailwind CSS": [("Tailwind CSS Docs", "https://tailwindcss.com/docs")],
    "Node.js": [("Node.js Learn", "https://nodejs.org/en/learn")],
    "FastAPI": [("FastAPI Tutorial", "https://fastapi.tiangolo.com/tutorial/")],
    "Django": [("Django Tutorial", "https://docs.djangoproject.com/en/stable/intro/tutorial01/")],
    "Flask": [("Flask Quickstart", "https://flask.palletsprojects.com/en/stable/quickstart/")],
    "Spring Boot": [("Spring Guides", "https://spring.io/guides")],
    "SQL": [("PostgreSQL Tutorial (official)", "https://www.postgresql.org/docs/current/tutorial.html")],
    "PostgreSQL": [("PostgreSQL Documentation", "https://www.postgresql.org/docs/current/")],
    "MongoDB": [("MongoDB University", "https://learn.mongodb.com/")],
    "Redis": [("Redis Docs", "https://redis.io/docs/")],
    "SQLAlchemy": [("SQLAlchemy Unified Tutorial", "https://docs.sqlalchemy.org/en/20/tutorial/")],
    "Docker": [("Docker Get Started", "https://docs.docker.com/get-started/")],
    "Kubernetes": [("Kubernetes Basics", "https://kubernetes.io/docs/tutorials/kubernetes-basics/")],
    "Git": [("Pro Git Book", "https://git-scm.com/book/en/v2")],
    "Linux": [("Linux Journey", "https://linuxjourney.com/")],
    "Terraform": [("Terraform Tutorials", "https://developer.hashicorp.com/terraform/tutorials")],
    "AWS": [("AWS Skill Builder", "https://skillbuilder.aws/")],
    "Azure": [("Microsoft Learn: Azure", "https://learn.microsoft.com/en-us/training/azure/")],
    "GCP": [("Google Cloud Skills Boost", "https://www.cloudskillsboost.google/")],
    "Machine Learning": [("scikit-learn User Guide", "https://scikit-learn.org/stable/user_guide.html")],
    "scikit-learn": [("scikit-learn Tutorials", "https://scikit-learn.org/stable/tutorial/index.html")],
    "Deep Learning": [("PyTorch Tutorials", "https://pytorch.org/tutorials/")],
    "PyTorch": [("PyTorch Tutorials", "https://pytorch.org/tutorials/")],
    "TensorFlow": [("TensorFlow Tutorials", "https://www.tensorflow.org/tutorials")],
    "NLP": [("Hugging Face NLP Course", "https://huggingface.co/learn/nlp-course")],
    "Hugging Face": [("Hugging Face Learn", "https://huggingface.co/learn")],
    "spaCy": [("spaCy 101", "https://spacy.io/usage/spacy-101")],
    "Pandas": [("pandas: 10 minutes to pandas", "https://pandas.pydata.org/docs/user_guide/10min.html")],
    "NumPy": [("NumPy Quickstart", "https://numpy.org/doc/stable/user/quickstart.html")],
    "LangChain": [("LangChain Docs", "https://python.langchain.com/docs/")],
    "LangGraph": [("LangGraph Docs", "https://langchain-ai.github.io/langgraph/")],
    "LLM": [("Anthropic Docs", "https://docs.claude.com/")],
    "Prompt Engineering": [("Anthropic Prompt Engineering Guide", "https://docs.claude.com/en/docs/build-with-claude/prompt-engineering/overview")],
    "RAG": [("LangChain RAG Tutorial", "https://python.langchain.com/docs/tutorials/rag/")],
    "Data Structures": [("NeetCode Roadmap", "https://neetcode.io/roadmap"), ("LeetCode", "https://leetcode.com/problemset/")],
    "Algorithms": [("NeetCode Roadmap", "https://neetcode.io/roadmap"), ("LeetCode", "https://leetcode.com/problemset/")],
    "System Design": [("System Design Primer", "https://github.com/donnemartin/system-design-primer")],
    "REST APIs": [("MDN HTTP Overview", "https://developer.mozilla.org/en-US/docs/Web/HTTP/Overview")],
    "Selenium": [("Selenium Documentation", "https://www.selenium.dev/documentation/")],
    "Playwright": [("Playwright Docs", "https://playwright.dev/docs/intro")],
    "Unit Testing": [("pytest Docs", "https://docs.pytest.org/en/stable/getting-started.html")],
    "Postman": [("Postman Learning Center", "https://learning.postman.com/docs/getting-started/overview/")],
    "Flutter": [("Flutter Docs", "https://docs.flutter.dev/get-started")],
    "Android": [("Android Developers Courses", "https://developer.android.com/courses")],
    "Power BI": [("Microsoft Learn: Power BI", "https://learn.microsoft.com/en-us/power-bi/")],
    "Tableau": [("Tableau Learning", "https://www.tableau.com/learn/training")],
}
GENERIC_RESOURCE = ("roadmap.sh", "https://roadmap.sh/")


def _pattern(term: str) -> re.Pattern:
    esc = re.escape(term.lower())
    # custom boundaries so "C++", "C#", ".NET", "Node.js" work
    return re.compile(rf"(?<![A-Za-z0-9+#]){esc}(?![A-Za-z0-9+#])", re.I)


@lru_cache(maxsize=1)
def _compiled() -> list[tuple[str, re.Pattern]]:
    out = []
    for name, (_, aliases) in TAXONOMY.items():
        for term in [name, *aliases]:
            out.append((name, _pattern(term)))
    return out


# "C", "R", "Go" collide with ordinary words/letters; require extra evidence.
_AMBIGUOUS = {"C", "R", "Go"}


def extract_skills(text: str) -> list[str]:
    """Return canonical technical skills found in text, in taxonomy order."""
    if not text:
        return []
    found: set[str] = set()
    for name, pat in _compiled():
        if name in found:
            continue
        if name in _AMBIGUOUS:
            if name == "C" and re.search(r"(?<![A-Za-z])C(?:\s*[,/|•]\s*|\s+programming|\s+language)", text):
                found.add(name)
            elif name == "R" and re.search(r"\bR\s*(?:programming|language|studio)|(?:Python|SQL)\s*[,/|]\s*R\b", text):
                found.add(name)
            elif name == "Go" and re.search(r"\bGolang\b|\bGo\s*(?:programming|language|,|/)", text):
                found.add(name)
            continue
        if pat.search(text):
            found.add(name)
    return [n for n in TAXONOMY if n in found]


def extract_soft_skills(text: str) -> list[str]:
    low = (text or "").lower()
    return [name for name, kws in SOFT_SKILLS.items() if any(k in low for k in kws)]


def category_of(skill: str) -> str:
    return TAXONOMY.get(skill, ("Other", []))[0]


def resources_for(skill: str) -> list[dict]:
    items = RESOURCES.get(skill)
    if not items:
        items = [GENERIC_RESOURCE]
    return [{"title": t, "url": u} for t, u in items]


def role_requirements(role: str) -> tuple[list[str], list[str]] | None:
    """Fuzzy-match a free-text role to a known role profile."""
    if not role:
        return None
    low = role.lower().strip()
    for name, req in ROLES.items():
        if low == name.lower():
            return req
    # keyword fallbacks
    keymap = [
        (("ai engineer", "genai", "llm"), "AI Engineer"),
        (("machine learning", "ml engineer"), "Machine Learning Engineer"),
        (("data scien",), "Data Scientist"),
        (("data analy",), "Data Analyst"),
        (("full stack", "full-stack", "fullstack"), "Full Stack Developer"),
        (("front", "ui developer", "react"), "Frontend Developer"),
        (("back", "api developer", "python developer", "java developer"), "Backend Developer"),
        (("devops", "sre", "cloud engineer"), "DevOps Engineer"),
        (("qa", "test", "sdet"), "QA / Test Automation Engineer"),
        (("software", "sde", "developer", "engineer"), "Software Engineer"),
    ]
    for keys, name in keymap:
        if any(k in low for k in keys):
            return ROLES[name]
    return None
