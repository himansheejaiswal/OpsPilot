
from pathlib import Path
import re

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


# ==========================================
# CONFIGURATION
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent
KNOWLEDGE_DIR = PROJECT_ROOT / "knowledge"

TOP_K = 3
MIN_SIMILARITY = 0.01


# ==========================================
# KNOWLEDGE DOCUMENT LOADER
# ==========================================

def load_knowledge_documents():
    """
    Load Markdown knowledge documents and split
    them into sections using level-2 headings.
    """

    documents = []

    if not KNOWLEDGE_DIR.exists():
        return documents

    for file_path in KNOWLEDGE_DIR.glob("*.md"):
        content = file_path.read_text(encoding="utf-8")

        sections = re.split(r"(?m)^##\s+", content)

        for section in sections:
            section = section.strip()

            if not section:
                continue

            lines = section.splitlines()

            title = lines[0].strip().lstrip("#").strip()
            text = "\n".join(lines[1:]).strip()

            if text:
                documents.append({
                    "title": title,
                    "content": text,
                    "source": file_path.name
                })

    return documents


# ==========================================
# BUILD SEARCH INDEX
# ==========================================

def build_knowledge_index():
    """
    Build a TF-IDF index from the loaded documents.
    """

    documents = load_knowledge_documents()

    if not documents:
        return {
            "success": False,
            "message": "No knowledge documents were found.",
            "documents": [],
            "vectorizer": None,
            "matrix": None
        }

    vectorizer = TfidfVectorizer(
        lowercase=True,
        stop_words="english",
        ngram_range=(1, 2)
    )

    contents = [
        f"{document['title']} {document['content']}"
        for document in documents
    ]

    matrix = vectorizer.fit_transform(contents)

    return {
        "success": True,
        "message": "Knowledge index built successfully.",
        "documents": documents,
        "vectorizer": vectorizer,
        "matrix": matrix
    }


# ==========================================
# SEARCH KNOWLEDGE
# ==========================================

def search_knowledge(query: str, top_k: int = TOP_K):
    """
    Find the most relevant knowledge sections
    for a given incident query.
    """

    if not query or not query.strip():
        return {
            "success": False,
            "error": "Search query cannot be empty.",
            "results": []
        }

    if top_k < 1:
        return {
            "success": False,
            "error": "top_k must be at least 1.",
            "results": []
        }

    index = build_knowledge_index()

    if not index["success"]:
        return {
            "success": False,
            "error": index["message"],
            "results": []
        }

    try:
        query_vector = index["vectorizer"].transform([query])

        scores = cosine_similarity(
            query_vector,
            index["matrix"]
        ).flatten()

        ranked_indices = scores.argsort()[::-1]

        results = []

        for index_position in ranked_indices:
            score = float(scores[index_position])

            if score < MIN_SIMILARITY:
                continue

            document = index["documents"][index_position]

            results.append({
                "title": document["title"],
                "source": document["source"],
                "similarity_score": round(score, 4),
                "content": document["content"]
            })

            if len(results) >= top_k:
                break

        return {
            "success": True,
            "query": query,
            "total_matches": len(results),
            "results": results,
            "retrieval_method": "TF-IDF + Cosine Similarity"
        }

    except Exception as error:
        return {
            "success": False,
            "error": f"Knowledge search failed: {error}",
            "results": []
        }


# ==========================================
# KNOWLEDGE BASE SUMMARY
# ==========================================

def get_knowledge_summary():
    """
    Return information about the available knowledge base.
    """

    documents = load_knowledge_documents()

    return {
        "success": True,
        "knowledge_directory": str(KNOWLEDGE_DIR),
        "document_count": len(documents),
        "documents": [
            {
                "title": document["title"],
                "source": document["source"]
            }
            for document in documents
        ],
        "retrieval_method": "TF-IDF + Cosine Similarity"
    }
