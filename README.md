# Hayvan Bakimi AI Chatbot

Türkçe hayvan bakımı konularında yapay zeka tabanlı sohbet robotu. TF-IDF kullanarak hızlı veri taraması ve OpenAI/Gemini API entegrasyonu ile yapay cevaplar sunar.

## Özellikler

- **Otomatik Veri Yükleme**: Klasördeki tüm `.txt` dosyalarını otomatik olarak yükler (ayrıca `data/` klasörünü tarar)
- **TF-IDF Arama**: Scikit-learn ile hızlı ve doğru benzerlik araması
- **LLM Entegrasyonu**: OpenAI GPT-3.5-turbo ve Google Gemini desteği (fallback ile)
- **Web API**: Flask tabanlı `/chat` endpoint'i (website entegrasyonu için hazır)
- **CLI Arayüzü**: Komut satırından doğrudan sorgulama imkanı
- **Fallback Mekanizması**: LLM'ler başarısız olursa otomatik olarak yerel veri gösterir

## Kurulum

1. **Python paketlerini yükle**:

```bash
pip install -r requirements.txt
```

2. **API Anahtarlarını ayarla** (isteğe bağlı):
   - `.env` dosyasında veya `blabla.env.txt`'de aşağıdaki anahtarları belirt:
     ```
     OPENAI_API_KEY="sk-proj-..."
     GEMINI_API_KEY="..."
     ```

## Kullanım

### CLI (Komut Satırı)

**Yerel arama (LLM yok)**:

```bash
python rag_chatbot.py --no-llm "Kediler sut icebilir mi?"
```

**LLM ile cevap** (OpenAI/Gemini):

```bash
python rag_chatbot.py "Kopekler ne yemeli?"
```

**Top-k sonuç**:

```bash
python rag_chatbot.py --top-k 5 "Kedi bacak kirigi belirtileri nelerdir?"
```

**Interaktif mod** (CLI):

```bash
python rag_chatbot.py
# Ardından soruları yazin; çıkmak için boş bırakip Enter
```

### Web API (Flask)

1. **Sunucuyu başlat**:

```bash
python web_chatbot.py
```

2. **Tarayıcıda aç**:

   - http://localhost:5000/ (gösterici arayüz)

3. **API çağrısı örneği**:

```bash
curl -X POST http://localhost:5000/chat \
  -H "Content-Type: application/json" \
  -d '{"query": "Kedi beslenme", "no_llm": false, "top_k": 3}'
```

4. **Sağlık kontrolü**:

```bash
curl http://localhost:5000/health
```

### Website Entegrasyonu

JavaScript ile HTML sayfanıza embed etme:

```html
<script src="https://cdn.jsdelivr.net/npm/axios/dist/axios.min.js"></script>
<script>
  async function askBot(question) {
    const response = await fetch("http://localhost:5000/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query: question, no_llm: false, top_k: 3 }),
    });
    const data = await response.json();
    return data.answer;
  }
</script>
```

## API Endpoint'leri

### POST `/chat`

İstek örneği:

```json
{
  "query": "Hayvan sahiplendirmede neler onemli?",
  "no_llm": false,
  "top_k": 3
}
```

Cevap örneği:

```json
{
  "retrieval": [
    {
      "text": "Hayvan sahiplendirmede nelere dikkat edilmeli? ...",
      "score": 0.45,
      "source": "hayvan_bakim_verileri.txt.txt"
    }
  ],
  "answer": "Hayvan sahiplendirmesinde en önemli konular..."
}
```

### GET `/health`

Sunucu durumunu kontrol et:

```json
{
  "status": "ok",
  "chunks": 6
}
```

## Dizin Yapısı

```
ragmimarisi/
├── rag_chatbot.py          # Ana RAG sistemi (CLI + indexing)
├── web_chatbot.py          # Flask web API
├── index.html              # Web arayüzü
├── requirements.txt        # Python bağımlılıkları
├── blabla.env.txt          # Ortam değişkenleri (API anahtarları)
├── hayvan_bakim_verileri.txt.txt  # Örnek veri dosyası
└── data/                   # (opsiyonel) Ek veri dosyaları
```

## Veri Ekleme

1. `.txt` formatında veri dosyaları oluştur
2. Ana klasöre veya `data/` klasörüne yerleştir
3. Script otomatik olarak yükleyecektir

Örnek (`hayvan_bakim_verileri.txt.txt`):

```
Kediler sut icebilir mi?
Hayir. Cogu kedi laktoz intoleransi oldugunden sut mide sorunlarina yol acar.
Su icmeleri yeterlidir.

Kopekler kac kez yemeli?
Yetiskin kopekler gunluk 1-2 ogunde yemeli, yavru kopekler 3-4 ogunde yemeli...
```

## Yapılandırma

### OpenAI API Key

- `.env` dosyasında: `OPENAI_API_KEY="sk-proj-..."`
- Model ayarı: `generate_answer_openai` içinde `model` parametresini değiştir

### Gemini API Key

- `.env` dosyasında: `GEMINI_API_KEY="..."`
- Model ayarı: `generate_answer_gemini` içinde `model` parametresini değiştir

### Chunking Ayarları

- `rag_chatbot.py` içinde `chunk_size` ve `chunk_overlap` değerlerini düzenle:

```python
chunks = simple_chunk_text(text, chunk_size=800, chunk_overlap=100)
```

### Port Ayarları (Web)

- `web_chatbot.py` başlatırken: `PORT=8080 python web_chatbot.py`
- Kodda: `app.run(port=8080)`

## Deployment

### Üretim (Production)

Flask geliştirme sunucusu yerine Gunicorn kullan:

```bash
pip install gunicorn
gunicorn -w 4 -b 0.0.0.0:5000 web_chatbot:app
```

### Docker (Opsiyonel)

Dockerfile örneği:

```dockerfile
FROM python:3.10
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
CMD ["gunicorn", "-w", "4", "-b", "0.0.0.0:5000", "web_chatbot:app"]
```

## Hata Giderme

| Hata                         | Çözüm                                                    |
| ---------------------------- | -------------------------------------------------------- |
| "scikit-learn yüklü değil"   | `pip install scikit-learn`                               |
| "No module named 'openai'"   | `pip install openai==2.8.1`                              |
| "API 401 invalid_api_key"    | OpenAI API key'ini kontrol et                            |
| "API 429 insufficient_quota" | OpenAI hesabında bakiye yok; ödeme gerekli               |
| ".txt dosyası bulunamadı"    | Veri dosyasını `hayvan_bakim_verileri.txt` adıyla kaydet |

## Performans

- **Veri yükleme**: 3 MB = ~1 saniye
- **Arama**: TF-IDF = <100ms
- **LLM çağrısı**: OpenAI = 1-5 saniye (network bağlantısına göre)
- **Fallback**: <10ms (yerel veriden özet)

## Lisans

MIT

## İletişim

Sorular veya öneriler için proje sahibine ulaşın.
