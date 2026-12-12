import random

from backend.tools.base import Tool, ToolContext, ToolError

MAX_COUNT = 10

# topic -> list of (question, key points a good answer covers). Used by answer_scorer too.
BANK: dict[str, list[tuple[str, list[str]]]] = {
    "dsa": [
        ("What is the difference between an array and a linked list?",
         ["contiguous memory", "index access O(1)", "insert delete O(1) at node", "extra pointer memory"]),
        ("How does a hash map work and what is a collision?",
         ["hash function", "buckets", "collision", "chaining or open addressing", "average O(1)"]),
        ("Explain binary search and its time complexity.",
         ["sorted array", "middle element", "halve the range", "O(log n)"]),
        ("What is the difference between BFS and DFS?",
         ["queue", "stack or recursion", "level by level", "shortest path in unweighted graph"]),
        ("What is dynamic programming? Give an example.",
         ["overlapping subproblems", "optimal substructure", "memoization or tabulation", "example"]),
        ("Compare quick sort and merge sort.",
         ["divide and conquer", "O(n log n)", "quick sort worst O(n^2)", "merge sort extra space", "stable"]),
        ("How do you detect a cycle in a linked list?",
         ["slow and fast pointer", "Floyd", "meet", "O(1) space"]),
    ],
    "dbms": [
        ("What is normalization? Explain 1NF, 2NF and 3NF.",
         ["remove redundancy", "atomic values", "partial dependency", "transitive dependency"]),
        ("What are ACID properties?",
         ["atomicity", "consistency", "isolation", "durability"]),
        ("What is an index and when should you not use one?",
         ["faster reads", "B-tree", "slower writes", "extra storage", "low selectivity"]),
        ("Difference between primary key, unique key and foreign key.",
         ["primary key not null unique", "one per table", "unique allows null", "foreign key references"]),
        ("What is a transaction deadlock and how is it handled?",
         ["waiting for each other", "locks", "detection", "timeout or rollback", "lock ordering"]),
        ("Explain the types of SQL joins.",
         ["inner join", "left join", "right join", "full outer join", "matching rows"]),
    ],
    "os": [
        ("What is the difference between a process and a thread?",
         ["own memory", "threads share memory", "lighter", "context switch"]),
        ("What is a deadlock? State the four conditions.",
         ["mutual exclusion", "hold and wait", "no preemption", "circular wait"]),
        ("Explain paging and virtual memory.",
         ["pages and frames", "page table", "page fault", "more memory than RAM"]),
        ("Compare CPU scheduling algorithms FCFS, SJF and Round Robin.",
         ["arrival order", "shortest job", "time quantum", "waiting time", "starvation"]),
        ("What is a semaphore? How is it different from a mutex?",
         ["counter", "wait and signal", "mutex ownership", "binary", "synchronization"]),
    ],
    "networks": [
        ("Explain the OSI model layers.",
         ["seven layers", "physical", "transport", "network", "application"]),
        ("Difference between TCP and UDP.",
         ["connection oriented", "reliable", "ordered", "UDP faster", "no guarantee"]),
        ("What happens when you type a URL in the browser?",
         ["DNS lookup", "TCP connection", "TLS handshake", "HTTP request", "render"]),
        ("What is the difference between HTTP and HTTPS?",
         ["encryption", "TLS", "certificate", "port 443"]),
        ("What is DNS and how does it work?",
         ["domain to IP", "resolver", "root and TLD servers", "caching"]),
    ],
    "oops": [
        ("What are the four pillars of OOP?",
         ["encapsulation", "abstraction", "inheritance", "polymorphism"]),
        ("Difference between method overloading and overriding.",
         ["same name different parameters", "compile time", "subclass", "runtime"]),
        ("What is the difference between an abstract class and an interface?",
         ["abstract methods", "can have state", "multiple interfaces", "contract"]),
        ("Explain composition vs inheritance.",
         ["has-a", "is-a", "loose coupling", "prefer composition"]),
    ],
    "python": [
        ("Difference between a list and a tuple in Python.",
         ["mutable", "immutable", "hashable", "faster"]),
        ("What are decorators?",
         ["function that wraps a function", "@ syntax", "add behaviour", "example"]),
        ("What is the GIL?",
         ["global interpreter lock", "one thread runs Python bytecode", "multiprocessing", "I/O bound threads"]),
        ("Explain generators and the yield keyword.",
         ["lazy", "yield", "memory efficient", "iterator"]),
        ("How is memory managed in Python?",
         ["reference counting", "garbage collector", "cycles", "private heap"]),
    ],
    "sql": [
        ("Write a query to find the second highest salary.",
         ["ORDER BY DESC", "LIMIT OFFSET", "or MAX with subquery", "DISTINCT"]),
        ("Difference between WHERE and HAVING.",
         ["filter rows", "before grouping", "after GROUP BY", "aggregates"]),
        ("What is a window function? Give an example.",
         ["OVER", "PARTITION BY", "ROW_NUMBER or RANK", "keeps rows"]),
        ("Difference between DELETE, TRUNCATE and DROP.",
         ["DELETE with WHERE", "rollback", "TRUNCATE all rows fast", "DROP removes table"]),
    ],
    "ml": [
        ("What is overfitting and how do you prevent it?",
         ["train well test badly", "regularization", "more data", "cross validation", "dropout or pruning"]),
        ("Explain the bias-variance trade-off.",
         ["bias underfitting", "variance overfitting", "model complexity", "total error"]),
        ("Difference between precision and recall.",
         ["true positives", "false positives", "false negatives", "F1 score"]),
        ("How does a decision tree decide where to split?",
         ["impurity", "Gini or entropy", "information gain", "best feature"]),
        ("What is RAG and why is it used with LLMs?",
         ["retrieve relevant documents", "embeddings", "vector search", "add to prompt", "fewer hallucinations"]),
        ("What are embeddings?",
         ["vectors", "meaning", "similar items close", "cosine similarity"]),
    ],
    "system_design": [
        ("How would you design a URL shortener?",
         ["unique short code", "database mapping", "redirect", "cache", "scale reads"]),
        ("What is caching and where would you use it?",
         ["store frequent data", "Redis", "faster reads", "invalidation", "TTL"]),
        ("Explain horizontal vs vertical scaling.",
         ["add machines", "bigger machine", "load balancer", "limits"]),
        ("What is a load balancer?",
         ["distributes requests", "round robin", "health checks", "no single point of failure"]),
    ],
    "web": [
        ("What is REST?",
         ["resources", "HTTP methods", "stateless", "status codes"]),
        ("How does JWT authentication work?",
         ["signed token", "header payload signature", "sent with each request", "expiry"]),
        ("What is CORS?",
         ["browser security", "different origin", "server allows origins", "preflight"]),
        ("Difference between server-side and client-side rendering.",
         ["HTML on server", "JavaScript in browser", "SEO", "first load"]),
    ],
    "hr": [
        ("Tell me about yourself.",
         ["current study or role", "key skills", "one or two projects", "why this role"]),
        ("Why should we hire you?",
         ["match to the role", "skills", "proof from projects", "attitude"]),
        ("Describe a challenge you faced in a project and how you solved it.",
         ["situation", "task", "action", "result", "what you learned"]),
        ("What are your strengths and weaknesses?",
         ["real strength with example", "real weakness", "how you are improving"]),
        ("Tell me about a time you worked in a team.",
         ["situation", "your role", "action", "result", "communication"]),
        ("Where do you see yourself in five years?",
         ["growth", "skills to learn", "link to company", "realistic"]),
    ],
}
ALIASES = {"data structures": "dsa", "algorithms": "dsa", "database": "dbms", "operating systems": "os",
           "operating system": "os", "computer networks": "networks", "cn": "networks", "oop": "oops",
           "machine learning": "ml", "ai": "ml", "design": "system_design", "system design": "system_design",
           "behavioural": "hr", "behavioral": "hr", "web development": "web", "backend": "web"}


def find_topic(raw) -> str:
    topic = str(raw or "").strip().lower().replace("-", " ")
    topic = ALIASES.get(topic, topic.replace(" ", "_"))
    if topic not in BANK:
        raise ToolError(f"Unknown topic '{raw}'. Topics: {', '.join(BANK)}")
    return topic


def key_points(question: str):
    """Key points stored for a question from the bank, or None."""
    q = question.strip().lower().rstrip("?.")
    for items in BANK.values():
        for text, points in items:
            if text.lower().rstrip("?.") == q:
                return points
    return None


def run(args: dict, ctx: ToolContext):
    topic = find_topic(args.get("topic"))
    try:
        count = max(1, min(int(args.get("count") or 5), MAX_COUNT))
    except (TypeError, ValueError):
        raise ToolError("'count' must be a number from 1 to 10.")
    items = BANK[topic]
    picked = random.Random(args.get("seed")).sample(items, min(count, len(items)))
    return {"topic": topic,
            "questions": [{"question": q, "key_points": p} for q, p in picked],
            "available_topics": list(BANK)}


TOOL = Tool(
    name="question_bank",
    description="Get interview practice questions with the key points a good answer covers. Topics: "
                + ", ".join(BANK) + ". Ask one question at a time in a mock interview.",
    args={"topic": "one of: " + ", ".join(BANK), "count": "how many questions, 1-10 (default 5)"},
    run=run,
)
