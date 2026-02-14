# API Referensi

## POST /chat

Sorguya dayalı cevap al.

### İstek

```json
{
  "query": "Kediler sut icebilir mi?",
  "no_llm": false,
  "top_k": 3
}
```

| Parametre | Tür     | Zorunlu                | Açıklama                             |
| --------- | ------- | ---------------------- | ------------------------------------ |
| query     | string  | Evet                   | Cevap verilecek soru                 |
| no_llm    | boolean | Hayır (default: false) | Sadece yerel arama yap, LLM kullanma |
| top_k     | integer | Hayır (default: 3)     | Kaç adet chunk döndürülecek          |

### Cevap

```json
{
  "retrieval": [
    {
      "text": "Chunk metni...",
      "score": 0.456,
      "source": "dosya_adi.txt"
    }
  ],
  "answer": "LLM tarafından üretilen cevap..."
}
```

### Hata Yanıtı

```json
{
  "error": "query gerekli",
  "retrieval": [],
  "answer": null
}
```

---

## GET /health

Sunucu durumu ve istatistikleri.

### Cevap

```json
{
  "status": "ok",
  "chunks": 6
}
```

---

## Örnek cURL Komutları

### Yerel arama (hızlı, API key gereksiz)

```bash
curl -X POST http://localhost:5000/chat \
  -H "Content-Type: application/json" \
  -d '{"query": "Kopek bakimi", "no_llm": true}'
```

### LLM ile (OpenAI/Gemini)

```bash
curl -X POST http://localhost:5000/chat \
  -H "Content-Type: application/json" \
  -d '{"query": "Kedi beslenme", "no_llm": false, "top_k": 5}'
```

### Sağlık Kontrolü

```bash
curl http://localhost:5000/health
```

---

## JavaScript Örneği

```javascript
async function chatWithBot(question) {
  const response = await fetch("/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      query: question,
      no_llm: false,
      top_k: 3,
    }),
  });

  const data = await response.json();

  if (data.error) {
    console.error("Hata:", data.error);
  } else {
    console.log("Cevap:", data.answer);
    console.log(
      "Kaynaklar:",
      data.retrieval.map((r) => r.source)
    );
  }
}

// Kullanım
chatWithBot("Hayvanlar icin ilk asi ne zaman yapilmali?");
```

---

## Python Örneği

```python
import requests
import json

BASE_URL = 'http://localhost:5000'

def chat(question, use_llm=True):
    payload = {
        'query': question,
        'no_llm': not use_llm,
        'top_k': 3
    }
    response = requests.post(f'{BASE_URL}/chat', json=payload)
    return response.json()

# Örnek kullanım
result = chat('Kedi tuvaletinin yerini degistirmek')
print('Cevap:', result.get('answer'))
print('Kaynak sayisi:', len(result.get('retrieval', [])))
```

---

## Yanıt Kodları

| Kod | Anlamı                       |
| --- | ---------------------------- |
| 200 | Başarılı                     |
| 400 | Geçersiz istek (query eksik) |
| 500 | Sunucu hatası                |

---

## Rate Limiting

Şu an rate limiting yok, ancak üretim için Gunicorn + nginx ile sınırlama eklenebilir.

---

## CORS

Flask-CORS aktif. Tüm `Origin`'lere izin verilir (üretimde sınırlandır):

```python
CORS(app, resources={r"/chat": {"origins": "https://example.com"}})
```
