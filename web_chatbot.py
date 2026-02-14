from flask import Flask, request, jsonify
import os

from rag_chatbot import (
    collect_text_files,
    build_corpus_from_files,
    build_tfidf_index,
    search_tfidf,
    search_keyword_fallback,
    generate_answer_openai,
    generate_answer_gemini,
)

try:
    from flask_cors import CORS
    cors_available = True
except ImportError:
    cors_available = False

app = Flask(__name__)
if cors_available:
    CORS(app)

# ---- Build indexes once at startup ----
FILES = collect_text_files()
CHUNKS = build_corpus_from_files(FILES) if FILES else []

VECT, X = None, None
if CHUNKS:
    try:
        VECT, X = build_tfidf_index(CHUNKS)
    except Exception as e:
        print(f"[WARN] TF-IDF index failed: {e}")
        VECT, X = None, None

@app.route("/")
def index():
    with open("index.html", "r", encoding="utf8") as f:
        return f.read()

@app.route("/health")
def health():
    return jsonify({
        "status": "ok",
        "files": len(FILES),
        "chunks": len(CHUNKS),
        "tfidf": bool(VECT is not None and X is not None),
        "port": int(os.getenv("PORT", 5000)),
    })

@app.route("/chat", methods=["POST"])
def chat():
    data = request.json or {}
    q = (data.get("query") or "").strip()
    use_llm = not bool(data.get("no_llm", False))
    top_k = int(data.get("top_k", 5))  # Daha fazla sonuç değerlendir

    if not q:
        return jsonify({"error": "query gerekli"}), 400

    # Retrieval (TF-IDF varsa onu kullan, yoksa anahtar kelime fallback)
    res = search_tfidf(CHUNKS, VECT, X, q, top_k=top_k)
    if not res:
        res = search_keyword_fallback(CHUNKS, q, top_k=top_k)
    # Keep useful context (NOT 120 chars)
    contexts = [t for (t, s, src) in res]

    response = {
        "retrieval": [{"text": t[:300], "score": s, "source": src} for (t, s, src) in res],
        "answer": None,
        "error_log": {},
    }

    # If retrieval empty, don’t pretend — tell user clearly
    if not contexts:
        # Anahtar kelime fallback'ten de sonuç yoksa daha açıklayıcı mesaj dön
        return jsonify({
            "answer": "Cevap bulunamadı. Lütfen soruyu daha net ve veri setindeki ifadeye yakın yazın (ör: 'Kedilerde kaç diş vardır?').",
            "retrieval": []
        })

    # LLM answer (suppress errors from user view)
    answer = None
    if use_llm:
        ans, err = generate_answer_openai(contexts, q)
        if ans and not err:
            answer = ans
        else:
            # Try Gemini silently
            ans2, err2 = generate_answer_gemini(contexts, q)
            if ans2 and not err2:
                answer = ans2

    # Fallback: return the best retrieved chunk snippet (concise answer only)
    if not answer:
        raw = contexts[0]
        # "Soru? Cevap" formatından sadece cevabı al
        if '?' in raw:
            parts = raw.split('?', 1)
            if len(parts) > 1:
                answer_part = parts[1].strip()
                # Virgül varsa ilk kısmı al
                if ',' in answer_part:
                    answer = answer_part.split(',')[0].strip() + '.'
                else:
                    # İlk cümleyi al
                    first_sent = answer_part.split('.')[0].strip()
                    answer = first_sent + '.' if first_sent else answer_part[:100]
            else:
                answer = raw[:100]
        else:
            answer = raw[:150]
        
        # Max 150 karakter
        answer = answer[:150]

    response["answer"] = answer
    # Don't show error_log to user
    return jsonify({"answer": answer, "retrieval": response["retrieval"]})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)))
