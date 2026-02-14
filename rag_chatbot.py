import os
import glob
import sys
import re
from pathlib import Path
from dotenv import load_dotenv
import requests
import math
from typing import Optional

# Load .env with fallback to common filenames
def _load_env_with_fallback():
    candidates = ['.env', 'blabla.env.txt', '.env.txt', 'env']
    for p in candidates:
        full = os.path.join(os.getcwd(), p)
        if os.path.exists(full):
            load_dotenv(full)
            print(f"Yüklenen env dosyası: {p}")
            return p
    load_dotenv()
    return None


_load_env_with_fallback()


# ------------------
# Akıllı Keyword Mapping Sistemi - KATILAMA RULES
# ------------------
# Sorun: Göz sorusuna ayak cevabı geliyor
# Çözüm: Kategori eşleşmesini ZORUNLU kıl

KEYWORD_GROUPS = {
    'ayak': {
        'variants': ['ayak', 'ayağı', 'ayaklar', 'ayaklarında'],
        'exclude': ['parmak'],  # Bacak alone = foot, not toe
        'category': 'leg',
    },
    'parmak': {
        'variants': ['parmak', 'parmağı', 'parmaklar'],
        'indicators': ['ayak parmak', 'kaç parmak'],  # Must have these too
        'category': 'toe',
    },
    'göz': {
        'variants': ['göz', 'gözler', 'gözleri', 'gözün', 'gözü'],
        'incompatible_with': ['ayak', 'parmak', 'kuyruk', 'kanat'],
        'category': 'eye',
    },
    'kulak': {
        'variants': ['kulak', 'kulaklar', 'kulaklarında'],
        'incompatible_with': ['göz', 'ayak'],
        'category': 'ear',
    },
    'kuyruk': {
        'variants': ['kuyruk', 'kuyruğu', 'kuyruğun', 'kuyruğunun'],
        'incompatible_with': ['ayak', 'göz', 'parmak'],
        'category': 'tail',
    },
    'diş': {
        'variants': ['diş', 'dişler', 'dişlerin', 'dişinin'],
        'incompatible_with': ['tüy', 'ayak'],
        'category': 'tooth',
    },
    'tüy': {
        'variants': ['tüy', 'tüyleri', 'tüylerin', 'tüyler'],
        'incompatible_with': ['diş', 'kanat'],
        'category': 'fur',
    },
    'kanat': {
        'variants': ['kanat', 'kanatlar', 'kanatlarında'],
        'incompatible_with': ['ayak', 'parmak', 'tüy'],
        'category': 'wing',
    },
    'burun': {
        'variants': ['burun', 'burnunun'],
        'incompatible_with': ['ayak'],
        'category': 'nose',
    },
    'kemik': {
        'variants': ['kemik', 'kemiği', 'kemikler'],
        'category': 'bone',
    },
    'bıyık': {
        'variants': ['bıyık', 'bıyıklar'],
        'incompatible_with': ['ayak', 'göz'],
        'category': 'whisker',
    },
}

# Ters indeks: variant -> grup_adı (KeyError hatasını çözer)
VARIANT_TO_GROUP = {}
for group_name, group_info in KEYWORD_GROUPS.items():
    for variant in group_info.get('variants', []):
        VARIANT_TO_GROUP[variant.lower()] = group_name


def normalize_query(query: Optional[str]) -> str:
    """Sorguyu normalize et - benzer kelime varyasyonlarını standartlaştır"""
    if not query:
        return ""
    q = query.lower()
    # Fiil normalizasyonu
    q = q.replace('bulunur', 'var')
    q = q.replace('bulunmaktadır', 'var')
    q = q.replace('vardır', 'var')
    q = q.replace('bulunmuş', 'var')
    return q


def detect_keywords(text: Optional[str]) -> dict:
    """Metinde hangi keyword gruplarının var olduğunu tespit et - KATILAMA KONTROL İLE"""
    if not text:
        return {}
    
    text_lower = text.lower()
    detected = {}
    found_groups = set()
    
    # Ters indeks kullanarak varyant bul
    for variant, group_name in VARIANT_TO_GROUP.items():
        if variant in text_lower:
            found_groups.add(group_name)
    
    # Her bulunan grup için incompatible_with kontrol et
    for group_name in found_groups:
        group_info = KEYWORD_GROUPS.get(group_name, {})
        incompatible = group_info.get('incompatible_with', [])
        is_incompatible = False
        
        # incompatible_with listesindeki GRUP ADLARI kontrol et
        for incomp_group_name in incompatible:
            if incomp_group_name in found_groups:
                is_incompatible = True
                break
        
        # Uyumsuzluk yoksa ekle
        if not is_incompatible:
            detected[group_name] = group_info.get('category', group_name)
    
    return detected


# ------------------
# Veri yükleyici
# ------------------
def collect_text_files(root=None):
    """Çalışma dizinindeki ve data/ altındaki tüm .txt dosyalarını toplayıp döner."""
    if root is None:
        root = os.getcwd()
    files = []
    # ana dizin ve data/ klasörü
    patterns = [
        os.path.join(root, '*.txt'),
        os.path.join(root, '*.txt.txt'),  # bazı dosyalar çift uzantı ile kaydedilmiş olabilir
        os.path.join(root, 'data', '**', '*.txt'),
        os.path.join(root, 'data', '**', '*.txt.txt'),
    ]
    for pat in patterns:
        for p in glob.glob(pat, recursive=True):
            files.append(p)
    # Deduplicate and return
    files = sorted(set(files))
    return files


class SimpleDoc:
    def __init__(self, text: str, source: str = None):
        self.page_content = text
        self.source = source


def simple_chunk_text(text: str, chunk_size: int = 800, chunk_overlap: int = 100):
    """Her satır bir chunk (Soru-Cevap formatı için optimize)"""
    chunks = []
    lines = text.strip().split('\n')
    
    for line in lines:
        line = line.strip()
        if not line:  # Boş satırları atla
            continue
        # Her satır bir soru-cevap çifti olduğu için direkt chunk yap
        chunks.append(SimpleDoc(line))
    
    return chunks


def build_corpus_from_files(file_paths):
    docs = []
    total = 0
    for p in file_paths:
        try:
            with open(p, 'r', encoding='utf8') as f:
                text = f.read()
        except Exception:
            # try cp1254 fallback
            with open(p, 'r', encoding='cp1254', errors='ignore') as f:
                text = f.read()
        total += len(text)
        chunks = simple_chunk_text(text)
        for c in chunks:
            c.source = p
            docs.append(c)
    print(f"Toplam {len(file_paths)} dosyadan {len(docs)} chunk oluşturuldu ({total} karakter).")
    return docs


# ------------------
# TF-IDF arama (sklearn)
# ------------------
try:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    print('[DEBUG] scikit-learn successfully imported')
except Exception as e:
    print(f'[ERROR] scikit-learn import failed: {e}')
    TfidfVectorizer = None
    cosine_similarity = None


def build_tfidf_index(chunks):
    if TfidfVectorizer is None:
        raise RuntimeError('scikit-learn yüklü değil. requirements.txt güncelleyin ve pip install -r requirements.txt çalıştırın')
    texts = [c.page_content for c in chunks]
    # Türkçe için optimize edilmiş TF-IDF parametreleri
    vect = TfidfVectorizer(
        max_features=10000,
        ngram_range=(1, 3),  # 1-3 kelimelik kombinasyonları da değerlendir
        min_df=1,  # Tüm kelimeleri dahil et
        lowercase=True
    )
    X = vect.fit_transform(texts)
    return vect, X


def extract_question(text: str) -> str:
    """Chunk'tan soru kısmını ayıkla. Format: 'Soru? Cevap.'"""
    if '?' in text:
        return text.split('?')[0].strip() + '?'
    return text.strip()


def search_tfidf(chunks, vect, X, query: Optional[str], top_k: int = 3):
    """Akıllı TF-IDF araması - kategori eşleşmesi ZORUNLU.
    PROBLEM ÇÖZÜMÜ: Göz sorusuna ayak cevabı geliyor → Kategori filterlemesi
    Çıktı: [(text, score, source), ...]"""
    if not chunks or not query:
        return []
    query = query or ""
    if vect is None or X is None:
        print('[DEBUG] TF-IDF index yok — anahtar kelime fallback kullanılacak.')
        return search_keyword_fallback(chunks, query, top_k=top_k)

    try:
        # 1. Sorguyu normalize et
        query_normalized = normalize_query(query)
        query_lower = query.lower()
        query_tokens = set(_tokenize(query))
        
        # 2. Sorgu için keyword kategorilerini tespit et (ZORUNLU)
        query_keywords = detect_keywords(query)
        
        # 3. TF-IDF ile arama yap
        qv = vect.transform([query])
        sims = cosine_similarity(qv, X)[0]
        
        # 4. Kategori filtreli skor hesaplayıcı
        scored_results = []
        for i, sim_score in enumerate(sims):
            if sim_score < 0.01:
                continue
                
            chunk_text = chunks[i].page_content
            chunk_lower = chunk_text.lower()
            
            # Chunk'ın keyword kategorilerini tespit et
            chunk_keywords = detect_keywords(chunk_text)
            
            # KATILAMA KONTROL: Sorgu kategorileri chunk'ta olmalı
            # Eğer sorguya göz sorusu varsa, ayak cevabı getirme!
            if query_keywords and chunk_keywords:
                query_categories = set(query_keywords.values())
                chunk_categories = set(chunk_keywords.values())
                
                # Kategori match YOKSA, bu chunk'ı skip et (çok düşük skor ver)
                category_match = len(query_categories & chunk_categories)
                
                if category_match == 0 and len(query_categories) > 0:
                    # Sorunun kategorisi, cevabın kategorisiyle eşleşmiyorsa
                    # 90% penalty ver - bu chunk'ı neredeyse rejekte et
                    final_score = float(sim_score) * 0.1
                else:
                    final_score = float(sim_score)
            else:
                final_score = float(sim_score)
            
            # BOOST 1: Kategori eşleşmesi
            if query_keywords and chunk_keywords:
                matching_categories = len(set(query_keywords.keys()) & set(chunk_keywords.keys()))
                if matching_categories > 0:
                    final_score += 0.4 * matching_categories
            
            # BOOST 2: Hayvan türü eşleşmesi (kedi/köpek/kuş)

            for animal in ['kedi', 'köpek', 'kuş']:
                if animal in query_lower and animal in chunk_lower:
                    final_score += 0.25
            
            # PENALTY 3: Keyword mismatch (keyword groups totally different)
            if query_keywords and chunk_keywords:
                # Eğer sorgu bir şey hakkında, chunk başka şey hakkında ise
                all_query_keys = set(query_keywords.keys())
                all_chunk_keys = set(chunk_keywords.keys())
                
                # Hiç ortak keyword yoksa penalty ver
                if not (all_query_keys & all_chunk_keys):
                    final_score *= 0.5
            
            # BOOST 4: Soru kısmında query kelimeleri varsa
            question_part = extract_question(chunk_text)
            q_lower = question_part.lower()
            query_token_match = sum(1 for t in query_tokens if t in q_lower)
            if query_token_match > 0:
                final_score += 0.1 * query_token_match
            
            src = getattr(chunks[i], 'source', None)
            scored_results.append((chunk_text, final_score, src))
        
        # Skora göre sırala
        scored_results.sort(key=lambda x: x[1], reverse=True)
        
        # En iyi top_k'yı döndür
        return scored_results[:top_k]
        
    except Exception as e:
        print(f'[DEBUG] Error in search_tfidf: {e}')
        import traceback
        traceback.print_exc()
        # Son çare olarak anahtar kelime fallback
        return search_keyword_fallback(chunks, query, top_k=top_k)


# ------------------
# TF-IDF yoksa anahtar kelime geri dönüş araması
# ------------------
def _tokenize(text: str):
    return re.findall(r"[a-zA-ZçğıöşüÇĞİÖŞÜ0-9]+", (text or "").lower())


def search_keyword_fallback(chunks, query: Optional[str], top_k: int = 3):
    """Basit anahtar kelime eşleşme skoru ile arama.
    - Sıklık bazlı skor + ifade içerenlere küçük bonus
    - Çıktı formatı: (text, score, source)
    """
    if not chunks or not query:
        return []
    query = query or ""
    q_tokens = _tokenize(query)
    if not q_tokens:
        return []

    results = []
    q_set = set(q_tokens)
    for i, c in enumerate(chunks):
        text = c.page_content
        t_tokens = _tokenize(text)
        if not t_tokens:
            continue
        overlap = sum(1 for t in t_tokens if t in q_set)
        if overlap == 0:
            continue
        # Jaccard benzeri normalizasyon
        denom = len(set(t_tokens) | q_set)
        score = overlap / denom if denom else 0.0
        # Doğrudan içeriyorsa küçük bonus
        if query.lower() in (text or "").lower():
            score += 0.05
        results.append((text, float(score), getattr(c, 'source', None)))

    # En iyi top_k
    results.sort(key=lambda x: x[1], reverse=True)
    return results[:top_k]


# ------------------
# LLM çağrıları
# ------------------
import time


def generate_answer_openai(top_texts, query, model: str = 'gpt-4o', max_tokens: int = 256, retries: int = 2):
    api_key = os.getenv('OPENAI_API_KEY')
    if not api_key:
        return None, 'OPENAI_API_KEY bulunamadı.'

    try:
        from openai import OpenAI
    except Exception as e:
        return None, f'openai paketi import edilemedi: {e}'

    system_prompt = (
        "Sen eğitimli, detaylı ve doğru bir veteriner asistanısın. "
        "KURALLARIN HEPSİNE UYMALSIN:\n"
        "1. Verilen bağlamdaki bilgiyi OLDUĞU GİBİ, AYNEN kullan\n"
        "2. Hiçbir bilgiyi kısaltma, değiştirme, özetleme YAPMA\n"
        "3. Sayısal verileri (örn: 5 parmak ön ayak, 4 arka ayak) TAMAMEN ve AYRI AYRI ver\n"
        "4. Eğer bağlamda eksik bilgi varsa, onu TAMAMINI yaz - yarım bırakma\n"
        "5. Cevap her zaman NET, AKICI ve ANLAŞILIR olmalı\n"
        "6. Eğer bilgi bağlamda yoksa: 'Bu bilgi verilerde bulunmamaktadır.' de\n"
        "7. Fazla açıklama ekleme, yalnızca sorulan şeyi cevapla"
    )
    context = '\n\n---\n\n'.join(top_texts)
    if len(context) > 2500:
        context = context[:2500]
    user_prompt = (
        f"BAĞLAM (Referans Bilgi):\n{context}\n\n"
        f"SORU: {query}\n\n"
        f"LÜTFEN DİKKAT ET:\n"
        f"- Bağlamdaki AYNI bilgiyi kullan\n"
        f"- Hiçbir şeyi değiştirme veya kısaltma\n"
        f"- Sayılar ve detaylar ÖNEMLİ - hepsi olmalı\n"
        f"- Eksik cevap verme\n"
        f"\nCEVAP:"
    )

    for attempt in range(retries + 1):
        try:
            client = OpenAI(api_key=api_key)
            resp = client.chat.completions.create(
                model=model,
                messages=[{'role': 'system', 'content': system_prompt}, {'role': 'user', 'content': user_prompt}],
                max_tokens=400,
                temperature=0.0,
            )
            # New SDK tarzı erişim
            if resp and hasattr(resp, 'choices') and resp.choices:
                ans = resp.choices[0].message.content
                if ans:
                    ans = ans.strip()
                    return ans, None
            return None, 'OpenAI response format error'
        except Exception as e:
            last_err = str(e)
            if attempt < retries:
                time.sleep(1 + attempt)
                continue
            return None, f'OpenAI hata: {last_err}'


def generate_answer_gemini(top_texts, query, model: str = 'gemini-pro', max_tokens: int = 256):
    api_key = os.getenv('GEMINI_API_KEY')
    if not api_key:
        return None, 'GEMINI_API_KEY bulunamadı.'
    
    context = '\n\n---\n\n'.join(top_texts)
    if len(context) > 1500:
        context = context[:1500]
    user_prompt = f"Bağlam:\n{context}\n\nSoru: {query}\n\nKURAL: SADECE 1 CÜMLE YAZACAKSIN!"
    
    # Use v1beta API for Gemini 2.0 Pro
    url = f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}'
    payload = {
        'contents': [{'parts': [{'text': user_prompt}]}],
        'generationConfig': {
            'temperature': 0.0,
            'maxOutputTokens': 200,
        }
    }
    try:
        r = requests.post(url, json=payload, timeout=15)
    except Exception as e:
        return None, f'HTTP hata: {e}'
    if r.status_code != 200:
        return None, f'Gemini HTTP {r.status_code}: {r.text}'
    try:
        j = r.json()
    except Exception as e:
        return None, f'Geçersiz JSON: {e}'
    # extract from v1 API response
    try:
        candidates = j.get('candidates') or []
        if candidates:
            cand = candidates[0]
            content = cand.get('content') or {}
            parts = content.get('parts') or []
            if parts and isinstance(parts[0], dict):
                text = parts[0].get('text', '').strip()
                if text:
                    # Extract only first sentence
                    if '.' in text:
                        text = text.split('.')[0] + '.'
                    return text, None
    except Exception as e:
        print(f'[DEBUG] Gemini response parse error: {e}')
    
    return None, 'Gemini cevapı alınamadı'


# ------------------
# CLI / main
# ------------------
if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(description='Geliştirilmiş RAG chatbot (TF-IDF + LLM)')
    parser.add_argument('--build-index', action='store_true', help='Tüm .txt dosyalarından index oluştur')
    parser.add_argument('--serve', action='store_true', help='Basit Flask API başlat (web_chatbot.py tercih edilir)')
    parser.add_argument('--no-llm', action='store_true', help='LLM çağrısını atla (yalnızca yerel arama)')
    parser.add_argument('--top-k', type=int, default=3, help='Kaç adet top chunk döndürüleceği')
    parser.add_argument('query', nargs='*', help='Sorgu metni (verilirse direkt çalıştırılır)')
    args = parser.parse_args()

    # collect files and build corpus
    files = collect_text_files()
    if not files:
        print('Uyarı: Klasörde .txt dosyası bulunamadı. Lütfen veri koyun (ör. hayvan_bakim_verileri.txt.txt).')
    chunks = build_corpus_from_files(files) if files else []

    vect = None
    X = None
    if chunks and TfidfVectorizer is not None:
        vect, X = build_tfidf_index(chunks)

    if args.build_index:
        print('Index oluşturuldu ve kaydedildi (geçici bellek).')
        sys.exit(0)

    if args.serve:
        print('Web server için `web_chatbot.py` kullanılmasını öneririm. Çalıştırın: python web_chatbot.py')
        sys.exit(0)

    # CLI query
    if args.query:
        query = ' '.join(args.query)
        if not chunks:
            print('Veri yok — önce .txt dosyalarınızı ekleyin.')
            sys.exit(1)
        res = search_tfidf(chunks, vect, X, query, top_k=args.top_k)
        if not res:
            print('Eşleşme bulunamadı.')
            sys.exit(0)
        print('\n--- Arama Sonuçları ---')
        for i, (text, score, source) in enumerate(res, start=1):
            print(f"\n[{i}] (benzerlik={score:.3f}) kaynak={source}\n{text[:800]}...")

        if args.no_llm:
            print('\n-- LLM çağrısı atlandı (--no-llm).')
            sys.exit(0)

        top_texts = [t for t, s, src in res]
        answer, err = generate_answer_openai(top_texts, query)
        if err:
            print('\nOpenAI yanıtı alınamadı:', err)
            gem_answer, gem_err = generate_answer_gemini(top_texts, query)
            if gem_err:
                print('\nGemini yanıtı alınamadı:', gem_err)
                fallback = "\n\n".join(t.strip() for t in top_texts)
                if len(fallback) > 2000:
                    fallback = fallback[:2000] + '...'
                print('\n--- Fallback Özeti ---')
                print(fallback)
            else:
                print('\n--- Gemini Yanıtı ---')
                print(gem_answer)
        else:
            print('\n--- OpenAI Yanıtı ---')
            print(answer)
    else:
        # interaktif
        if chunks:
            print('\nBasit arama moduna girdiniz. Çıkmak için boş bırakıp Enter basın.')
            while True:
                try:
                    q = input('\nSoru veya arama terimi: ').strip()
                except EOFError:
                    break
                if not q:
                    print('Çıkılıyor.')
                    break
                res = search_tfidf(chunks, vect, X, q, top_k=args.top_k)
                if not res:
                    print('Eşleşme bulunamadı.')
                    continue
                print(f"\nEn iyi {len(res)} sonuç:")
                for i, (text, score, source) in enumerate(res, start=1):
                    print(f"\n[{i}] (benzerlik={score:.3f}) kaynak={source}\n{text[:500]}...")
        else:
            print('Chunk yok; önce .txt dosyalarını ekleyin.')