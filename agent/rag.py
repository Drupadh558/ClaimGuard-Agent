from pathlib import Path
from pypdf import PdfReader

POLICY_DIR = Path(__file__).resolve().parent.parent / "data" / "policies"


def retrieve_policy_clauses(query: str, top_k: int = 2) -> list[dict]:
    results = []
    keywords = [w.lower() for w in query.split() if len(w) > 3]

    for pdf_path in POLICY_DIR.glob("*.pdf"):
        reader = PdfReader(str(pdf_path))
        for idx, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            score = sum(1 for k in keywords if k in text.lower())
            if score > 0:
                results.append(
                    {
                        "source": pdf_path.name,
                        "page": idx,
                        "score": score,
                        "excerpt": text[:400],
                    }
                )

    results.sort(key=lambda x: x["score"], reverse=True)
    return results[:top_k]
