import re, requests, json
p='c:/Users/Mehmet/Desktop/ragmimarisi/.env'
text=open(p,'r',encoding='utf8').read()
m=re.search(r'GEMINI_API_KEY\s*=\s*"([^"]+)"', text)
if not m:
    print('NO_KEY')
    raise SystemExit(1)
key=m.group(1)
print('KEY_LEN=',len(key))
# list models
url=f'https://generativelanguage.googleapis.com/v1beta2/models?key={key}'
try:
    r=requests.get(url,timeout=10)
    print('LIST_STATUS=',r.status_code)
    print('LIST_BODY_SNIPPET=', r.text[:800])
except Exception as e:
    print('LIST_ERROR',e)

# try generate
models=['text-bison-001','chat-bison-001','text-bison@001','chat-bison@001']
for model in models:
    url=f'https://generativelanguage.googleapis.com/v1beta2/models/{model}:generate?key={key}'
    payload={
        'prompt':{'text':'Kısa cevap: Kediler süt içebilir mi? 15 kelime.'},
        'maxOutputTokens':60,
        'temperature':0.0
    }
    try:
        r=requests.post(url,json=payload,timeout=15)
        print('\nMODEL:',model,'STATUS:',r.status_code)
        print('BODY:', r.text[:1000])
    except Exception as e:
        print('MODEL',model,'ERROR',e)
