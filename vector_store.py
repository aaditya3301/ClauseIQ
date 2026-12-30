"""Request-local retrieval. No global index or cross-document matches."""
from collections import Counter
import math
import re

STOP = set("a an and are as at be by can do does for from how i if in is it me of on or "
           "the this to what when where which who will with my much many please".split())


def tokens(text):
    return set(re.findall(r"\w+", text.casefold())) - STOP


def rank(chunks, questions, vectors=None):
    docs = [tokens(body) for _, body in chunks]
    freq = Counter(term for doc in docs for term in doc)
    weights = {t: 1 + math.log((len(docs)+1)/(n+1)) for t, n in freq.items()}
    for q, question in enumerate(questions):
        query = tokens(question)
        total = sum(weights.get(t, 1) for t in query) or 1
        scores = []
        for i, doc in enumerate(docs):
            score = sum(weights[t] for t in query & doc) / total
            if vectors:
                # Google Gemini embeddings have unit norm.
                similarity = sum(a*b for a, b in zip(vectors[i], vectors[len(docs)+q], strict=True))
                score = 0.75 * max(0, similarity) + 0.25 * score
            if score > (0.18 if vectors else 0):
                scores.append((score, i))
        scores.sort(key=lambda x: -x[0])
        yield [(round(s, 4), *chunks[i]) for s, i in scores[:5]]
