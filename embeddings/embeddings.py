from sentence_transformers import SentenceTransformer

model = SentenceTransformer("all-MiniLM-L6-v2")

sentences = [
    "I love dogs",
    "I like animals",
    "Python is a programming language"
]

embeddings = model.encode(sentences)

print(embeddings.shape)
print(embeddings[0])