# AI booking system for a barber

A working proof of concept I built for my own barber, who arranges appointments on his phone while cutting hair. Replies can take anywhere from minutes to several hours.

- **Customers** book any free minute on a web page, or by chatting with an AI assistant in Azerbaijani.
- **The barber** gets one panel: live bookings with a sound alert, cancellations, working hours, prices, and an AI summary of the day.
- **The AI never invents a time.** An n8n agent (Groq) calls tools on a FastAPI backend, and a PostgreSQL exclusion constraint blocks overlapping bookings.
- **Three answer paths:** ready answers from Redis with no AI call, RAG on Qdrant for the shop's rules, and the agent for everything else.
- **Evaluated by hand on 10 questions:** 9 were right the first time. The miss (the agent ignored closed days) was fixed in both the prompt and the API. See `FDE_PILOT.md`.

## Screenshots

![Home page of the booking site](docs/home.png)

| Choose a service | Pick any minute |
|---|---|
| ![Three illustrated services with prices](docs/services.png) | ![Hour and minute wheels](docs/time.png) |

**AI assistant** listing free times from the database, then booking one:

![Chat with the AI assistant in Azerbaijani](docs/chat.png)

**Barber's panel:** new bookings and working hours:

| Bookings | Working hours |
|---|---|
| ![New booking in the barber's panel](docs/panel.png) | ![Working hours for each day](docs/hours.png) |

## About the project

**Stack:** Python, FastAPI, SQLAlchemy, PostgreSQL, Redis, n8n, Qdrant, Gemini embeddings, Groq, LangChain, Docker, plain HTML/CSS/JS.

**Status:** runs on one computer and has not been piloted with real customers yet. Built with Claude as an AI coding assistant, as a project for the LTC Lab "AI - Stella" course. The rest of this README is in Azerbaijani.

---

# Bərbər üçün AI randevu sistemi

LTC Lab, "AI - Stella" kursunun layihəsi. Müştəri növbə və zəng gözləmədən randevu alır: ya təqvimlə, ya da AI köməkçiyə yazaraq. Bərbər isə hər şeyi bir paneldə görür.

## Nə edə bilir

**Müştəri**
- Gün, xidmət, model və istənilən dəqiqəni (məsələn, 15:13) seçib rezerv edir.
- Vaxt doludursa, sistem ən yaxın boş vaxta keçir.
- AI köməkçiyə öz sözləri ilə yazır: "ən tez hansı vaxt boşdur?", "sabah 17:20-ə yaz".
- "Randevum" səhifəsində rezervini və bərbərin yerini görür.

**Bərbər**
- Parolla girir, rezervləri görür və ləğv edir. Yeni rezervdə qırmızı nişan və səs gəlir.
- İş günlərini, saatlarını, naharı, qiymət və müddətləri özü dəyişir.
- "Günün xülasəsi" düyməsi ilə AI günü 2-3 cümlə ilə təsvir edir (ad və telefon AI-a göndərilmir).
- Günün rezervləri 00:00-da siyahıdan özü çıxır (bazada tarixçə kimi qalır).

**Avtomatik:** rezervə 1 saat qalanda n8n Telegram-a xatırlatma göndərir.

## Necə qurulub

```mermaid
flowchart LR
    M[Müştəri səhifəsi] --> API[FastAPI]
    P[Admin paneli] --> API
    API --> DB[(PostgreSQL)]
    API --> R[(Redis)]
    API -->|çat mesajı| N[n8n: AI Agent + Groq]
    N -->|boş saat, rezerv, qiymət| API
    N -->|RAG axtarışı| Q[(Qdrant)]
    X[n8n: hər dəqiqə] --> DB
    X --> T[Telegram]
```

**Çata gələn sualın 3 yolu var:**

| Sual | Cavab haradan gəlir | AI xərci |
|---|---|---|
| "Saqqal neçəyədir?", "ünvan haradır?" | Redis-dəki hazır cavab | Yoxdur |
| "Maşını hara qoyum?" | RAG: Qdrant-da mənaya görə axtarış, sonra AI | Var |
| "Sabah 17:20-ə yaz" | AI Agent aləti çağırır, API bazaya yazır | Var |

## Əsas qərarlar və səbəbləri

- **Boş vaxtı AI yox, API hesablayır.** AI yalnız alət çağırır və nəticəni deyir, ona görə saat uydura bilmir.
- **Üst-üstə düşməni baza özü bağlayır.** Xidmətlərin müddəti fərqlidir (30, 40, 60 dəq), ona görə `UNIQUE (gün, saat)` kifayət etmir. PostgreSQL-in `EXCLUDE` qaydası rezervlər arasında ən azı 10 dəqiqə saxlayır.
- **Boş saatlar keşlənmir.** Köhnə keş iki nəfəri eyni vaxta yazdıra bilərdi. Redis-də yalnız az dəyişən məlumat var (TTL 1 saat), bərbər qiyməti və ya saatı dəyişəndə silinir.
- **Rezerv silinmir**, statusu `legv` olur. Vaxt boşalır, tarixçə qalır.

## İşə salmaq (Windows, CMD)

Lazımdır: Docker Desktop, Python 3.12, işləyən n8n və Qdrant (Self-hosted AI Starter Kit), Groq və Gemini açarları, Telegram botu.

1. `.env.example` faylını `.env` adı ilə köçür, parolları yaz.
2. Baza və Redis: `docker compose up -d`
3. Cədvəllər (yalnız ilk dəfə): `docker exec -i berber_db psql -U berber -d berber < schema.sql`
4. Python: `python -m venv venv & call venv\Scripts\activate & pip install -r requirements.txt`
5. API: `uvicorn berber_api:app --reload --port 8000`
   Sonrakı dəfələr `basla.bat` faylına iki klik kifayətdir.
6. n8n-də bu faylları import et, credential-ları seç:
   - `berber_rag_yukle.json`: bir dəfə **Execute** (bilikləri Qdrant-a yazır)
   - `berber_agent.json`: **Publish**. Chat Trigger-dəki **Chat URL**-i `.env`-də `N8N_CHAT_URL` kimi yaz
   - `berber_xatirlatma.json`: Chat ID-ni yaz, **Publish**

| Səhifə | Ünvan |
|---|---|
| Müştəri | http://127.0.0.1:8000 |
| Admin | http://127.0.0.1:8000/admin |
| Swagger | http://127.0.0.1:8000/docs |

## Fayllar

| Fayl | Nə üçündür |
|---|---|
| `berber_api.py` | Əsas API: boş vaxtlar, rezerv, çat |
| `admin_api.py` | Admin paneli (APIRouter) |
| `xulase.py` | "Günün xülasəsi": LangChain zənciri |
| `kes.py` | Redis: Cache Aside, TTL, keşi silmək |
| `hazir_cavab.py` | Sadə suallara AI-sız cavab |
| `schema.sql` | Cədvəllər və ilk məlumat |
| `bilik.txt` | RAG üçün bərbər haqqında mətn |
| `index.html`, `admin.html` | Müştəri səhifəsi və panel |
| `berber_*.json` | n8n workflow-ları |

## Kurs mövzuları layihədə

| Dərs | Harada |
|---|---|
| Python əsasları | `bos_saatlar`, `/free`, `movzu_tap` |
| SQL, PostgreSQL | `schema.sql`, xatırlatmada `$1` parametrli sorğu |
| SQLAlchemy | `berber_api.py`-də ORM modelləri |
| Docker compose | `docker-compose.yml` |
| #10 FastAPI, Pydantic | Endpoint-lər, `Field`, APIRouter, 401, 404, 422 |
| #11 async, Redis | `kes.py`, `/services` (`X-Kes` başlığı mənbəni göstərir) |
| #12 RAG, AI Agent | n8n: 5 alət, Memory, chunk 500, overlap 50 |
| #13 Prompt, Groq | `agent_prompt.txt`: rol, qaydalar, nümunələr |
| #14 FDE | `FDE_PILOT.md` |
| #15 LangChain, LCEL | `xulase.py`: prompt, model, parser, structured output |

## Təhlükəsizlik

- Parol və açarlar yalnız `.env`-də və n8n credential-larındadır, kodda yoxdur.
- Parolsuz heç kim rezervləri və telefonları görə bilmir (401).

## Hələ olmayanlar

- Xatırlatma demoda bir Telegram çatına gedir. Müştəridən yalnız telefon alınır, real istifadədə SMS və ya WhatsApp lazımdır.
- Sistem hələ yalnız bir kompüterdə işləyir, internetə qoyulmayıb.
- "Randevum" yalnız saytdan edilən rezervləri göstərir, AI çatla yazılanları yox.
- Agentin yaddaşı bir söhbət boyu qalır, n8n yenidən başlayanda silinir.
- `bilik.txt`-dəki ödəniş, dayanacaq və gecikmə qaydaları nümunədir, bərbərlə dəqiqləşdirilməlidir.
