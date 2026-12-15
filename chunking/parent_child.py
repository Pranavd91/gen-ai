document = """
Employees receive 24 days of annual leave per year.
Unused leave can be carried forward up to 10 days.
Leave requests require manager approval.

Employees are eligible for 12 weeks of parental leave.
This benefit applies after six months of continuous service.
Employees must notify HR at least 30 days in advance.

Medical insurance covers employees and their dependents.
The company pays 80% of the insurance premium.
Claims must be submitted within 60 days.
"""


parents = {}

for i, paragraph in enumerate(document.strip().split("\n\n"), 1):
    parent_id = f"P{i}"
    parents[parent_id] = paragraph

#print(parents)    

import re

children = []

for parent_id, parent_text in parents.items():

    sentences = re.split(r'(?<=\.)\s+', parent_text)

    for i, sentence in enumerate(sentences, 1):
        children.append({
            "child_id": f"{parent_id}_C{i}",
            "parent_id": parent_id,
            "text": sentence
        })
        
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

vectorizer = TfidfVectorizer(stop_words="english")

child_vectors = vectorizer.fit_transform(
    [child["text"] for child in children]
)

def retrieve(query):

    query_vector = vectorizer.transform([query])

    scores = cosine_similarity(
        query_vector, child_vectors
    )[0]

    best_index = scores.argmax()

    if scores[best_index] <= 0:
        return None

    matched_child = children[best_index]

    parent_id = matched_child["parent_id"]

    matched_parent = parents[parent_id]

    return {
        "matched_child": matched_child["text"],
        "parent_id": parent_id,
        "parent_context": matched_parent,
        "score": float(scores[best_index])
    }


query = "How much parental leave do employees get?"

result = retrieve(query)

print("Matched Child:", result["matched_child"])
print("Parent ID:", result["parent_id"])
print("Parent Context:", result["parent_context"])