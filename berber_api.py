import json
import os
import urllib.request
from datetime import date, datetime, time, timedelta

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy import URL, create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from hazir_cavab import cavab_qur, movzu_tap
from kes import MELUMAT, XIDMETLER, hazir_acar, kesden_oxu, kese_yaz

# Parolu .env faylından oxuyur
load_dotenv()

url = URL.create(
    "postgresql+psycopg2",
    username="berber",
    password=os.getenv("DB_PASSWORD"),
    host="127.0.0.1",
    port=5434,
    database="berber",
)
engine = create_engine(url)

# İki müştəri arasındakı fasilə
FASILE = timedelta(minutes=10)

GUN_ADLARI = ["bazar ertəsi", "çərşənbə axşamı", "çərşənbə", "cümə axşamı", "cümə", "şənbə", "bazar"]


# ---------- Cədvəllər ----------
class Base(DeclarativeBase):
    pass


class Xidmet(Base):
    __tablename__ = "xidmet"
    kod: Mapped[str] = mapped_column(primary_key=True)
    ad: Mapped[str]
    qiymet: Mapped[float]
    deqiqe: Mapped[int]


class IsGunu(Base):
    __tablename__ = "is_gunu"
    gun: Mapped[int] = mapped_column(primary_key=True)
    isleyir: Mapped[bool]
    acilis: Mapped[time]
    baglanis: Mapped[time]
    nahar_bas: Mapped[time | None]
    nahar_son: Mapped[time | None]


class Rezerv(Base):
    __tablename__ = "rezerv"
    id: Mapped[int] = mapped_column(primary_key=True)
    ad: Mapped[str]
    telefon: Mapped[str]
    xidmet_kod: Mapped[str]
    baslama: Mapped[datetime]
    bitme: Mapped[datetime]
    qeyd: Mapped[str | None]
    status: Mapped[str] = mapped_column(default="aktiv")
    gorulub: Mapped[bool] = mapped_column(default=False)
    xatirladilib: Mapped[bool] = mapped_column(default=False)


# ---------- Boş saatların hesablanması ----------
# Günün açılışı, bağlanışı və tutulan vaxtları. Bağlı gündə None qaytarır
def gunun_vaxtlari(session, gun):
    is_gunu = session.get(IsGunu, gun.isoweekday())
    if is_gunu is None or not is_gunu.isleyir:
        return None

    acilis = datetime.combine(gun, is_gunu.acilis)
    baglanis = datetime.combine(gun, is_gunu.baglanis)

    # Həmin günün aktiv rezervləri
    rezervler = session.scalars(
        select(Rezerv).where(
            Rezerv.status == "aktiv",
            Rezerv.baslama < baglanis,
            Rezerv.bitme > acilis,
        )
    ).all()

    # Tutulan vaxtlar: rezervlər (10 dəqiqə fasilə ilə) və nahar
    tutulan = [(r.baslama - FASILE, r.bitme + FASILE) for r in rezervler]
    nahar = None
    if is_gunu.nahar_bas and is_gunu.nahar_son:
        nahar = (
            datetime.combine(gun, is_gunu.nahar_bas),
            datetime.combine(gun, is_gunu.nahar_son),
        )
        tutulan.append(nahar)
    return acilis, baglanis, tutulan, nahar


# Təklif olunan boş saatların siyahısı
def bos_saatlar(session, gun, deqiqe, basla=None):
    vaxtlar = gunun_vaxtlari(session, gun)
    if vaxtlar is None:
        return []
    acilis, baglanis, tutulan, _ = vaxtlar
    muddet = timedelta(minutes=deqiqe)

    # Bu gün üçün keçmiş saatları göstərmirik
    vaxt = max(acilis, basla) if basla else acilis
    indi = datetime.now()
    if vaxt < indi:
        vaxt = indi.replace(second=0, microsecond=0)
        vaxt += timedelta(minutes=10 - indi.minute % 10)

    saatlar = []
    while vaxt + muddet <= baglanis:
        toqqusan = [son for bas, son in tutulan if vaxt < son and vaxt + muddet > bas]
        if toqqusan:
            vaxt = max(toqqusan)
        else:
            saatlar.append(vaxt)
            vaxt += muddet + FASILE
    return saatlar


# ---------- API ----------
app = FastAPI(title="Berber API")


# Xidmətləri bazadan oxuyur
def xidmetleri_oxu():
    with Session(engine) as session:
        siyahi = session.scalars(select(Xidmet).order_by(Xidmet.qiymet)).all()
        return [
            {"kod": x.kod, "ad": x.ad, "qiymet": float(x.qiymet), "deqiqe": x.deqiqe}
            for x in siyahi
        ]


# Cache Aside: əvvəl Redis, orada yoxdursa baza, sonra Redis-ə yaz
@app.get("/services")
async def services(cavab: Response):
    siyahi = await kesden_oxu(XIDMETLER)
    if siyahi is not None:
        cavab.headers["X-Kes"] = "Redis"
        return siyahi
    siyahi = await run_in_threadpool(xidmetleri_oxu)
    await kese_yaz(XIDMETLER, siyahi)
    cavab.headers["X-Kes"] = "Baza"
    return siyahi


# Bərbər haqqında sənəd (ünvan, qaydalar). n8n bunu RAG üçün Qdrant-a yükləyir
def bilik_oxu():
    with open("bilik.txt", encoding="utf-8") as f:
        return f.read()


@app.get("/bilik", response_class=PlainTextResponse)
def bilik():
    return bilik_oxu()


# Xidmətlər, qiymətlər, iş saatları və ünvan bir yerdə
def melumati_oxu():
    with Session(engine) as session:
        gunler = session.scalars(select(IsGunu).order_by(IsGunu.gun)).all()
        is_saatlari = []
        for g in gunler:
            ad = GUN_ADLARI[g.gun - 1].capitalize()
            if not g.isleyir:
                is_saatlari.append(f"{ad}: istirahət günü.")
                continue
            nahar = f", nahar {g.nahar_bas:%H:%M}–{g.nahar_son:%H:%M}" if g.nahar_bas else ""
            is_saatlari.append(f"{ad}: {g.acilis:%H:%M}–{g.baglanis:%H:%M}{nahar}.")
    # "Ünvan: ..." və "Xəritə: ..." sətirləri bilik.txt faylından gəlir
    setirler = dict(x.split(": ", 1) for x in bilik_oxu().splitlines() if x.startswith(("Ünvan: ", "Xəritə: ")))
    return {"xidmetler": xidmetleri_oxu(), "is_saatlari": is_saatlari, "unvan": setirler.get("Ünvan", ""), "xerite": setirler.get("Xəritə", "")}


async def melumat_al():
    melumat = await kesden_oxu(MELUMAT)
    if melumat is None:
        melumat = await run_in_threadpool(melumati_oxu)
        await kese_yaz(MELUMAT, melumat)
    return melumat


@app.get("/info")
async def info():
    return await melumat_al()


@app.get("/slots")
def slots(gun: date, xidmet: str):
    with Session(engine) as session:
        x = session.get(Xidmet, xidmet)
        if x is None:
            raise HTTPException(status_code=404, detail="Belə xidmət yoxdur")
        saatlar = bos_saatlar(session, gun, x.deqiqe)
        is_gunu = session.get(IsGunu, gun.isoweekday())
        return {
            "gun": gun,
            "istirahet_gunu": is_gunu is None or not is_gunu.isleyir,
            "xidmet": x.ad,
            "bos_saatlar": [s.strftime("%H:%M") for s in saatlar],
        }


# Saat çarxı üçün: hansı aralıqda istənilən dəqiqəyə yazılmaq olar
@app.get("/free")
def free(gun: date, xidmet: str):
    with Session(engine) as session:
        x = session.get(Xidmet, xidmet)
        if x is None:
            raise HTTPException(status_code=404, detail="Belə xidmət yoxdur")
        vaxtlar = gunun_vaxtlari(session, gun)
        if vaxtlar is None:
            return {"araliqlar": [], "is_saati": None, "nahar": None}

        acilis, baglanis, tutulan, nahar = vaxtlar
        muddet = timedelta(minutes=x.deqiqe)
        en_gec = baglanis - muddet
        # Bu gün üçün keçmiş dəqiqələri çıxırıq
        vaxt = max(acilis, datetime.now().replace(second=0, microsecond=0) + timedelta(minutes=1))

        araliqlar = []
        for bas, son in sorted(tutulan):
            axir = min(bas - muddet, en_gec)
            if vaxt <= axir:
                araliqlar.append((vaxt, axir))
            vaxt = max(vaxt, son)
        if vaxt <= en_gec:
            araliqlar.append((vaxt, en_gec))

        def yaz(cut):
            return [t.strftime("%H:%M") for t in cut]

        return {
            "araliqlar": [yaz(a) for a in araliqlar],
            "is_saati": yaz((acilis, baglanis)),
            "nahar": yaz(nahar) if nahar else None,
        }


# AI agent üçün: hər xidmətə ən tez hansı gün və saatda yazılmaq olar
@app.get("/next")
def next_free(gun: date | None = None):
    bu_gun = date.today()
    basla = max(gun or bu_gun, bu_gun)
    netice = []
    with Session(engine) as session:
        for x in session.scalars(select(Xidmet).order_by(Xidmet.deqiqe)).all():
            # Günləri bir-bir yoxlayır, ilk boş günü tapan kimi dayanır
            for i in range(14):
                g = basla + timedelta(days=i)
                saatlar = bos_saatlar(session, g, x.deqiqe)
                if saatlar:
                    ferq = (g - bu_gun).days
                    ad = {0: "bu gün, ", 1: "sabah, "}.get(ferq, "") + GUN_ADLARI[g.weekday()]
                    netice.append(
                        {
                            "xidmet": x.kod,
                            "gun": g,
                            "gun_adi": ad,
                            "en_tez": saatlar[0].strftime("%H:%M"),
                            "sonraki_saatlar": [t.strftime("%H:%M") for t in saatlar[1:4]],
                        }
                    )
                    break
        # Müştərinin dediyi gün: istirahətdir, doludur, yoxsa yer var?
        is_gunu = session.get(IsGunu, basla.isoweekday())
        if is_gunu is None or not is_gunu.isleyir:
            hal = "istirahət günüdür, bərbər işləmir"
        elif any(n["gun"] == basla for n in netice):
            hal = "yer var"
        else:
            hal = "yer qalmayıb"
    return {"istenen_gun": f"{basla}, {GUN_ADLARI[basla.weekday()]}: {hal}", "en_tez_vaxtlar": netice}


# Müştəridən gələn məlumat
class RezervSorgu(BaseModel):
    ad: str = Field(min_length=2, max_length=50)
    telefon: str = Field(min_length=7, max_length=20)
    xidmet: str
    vaxt: datetime
    qeyd: str | None = Field(default=None, max_length=300)


@app.post("/book")
def book(s: RezervSorgu):
    vaxt = s.vaxt.replace(tzinfo=None, second=0, microsecond=0)
    with Session(engine) as session:
        x = session.get(Xidmet, s.xidmet)
        if x is None:
            raise HTTPException(status_code=404, detail="Belə xidmət yoxdur")

        # İstənilən vaxtdan sonrakı ilk boş vaxt elə həmin vaxtdırsa, yer boşdur
        sonraki = bos_saatlar(session, vaxt.date(), x.deqiqe, basla=vaxt)
        if sonraki and sonraki[0] == vaxt:
            r = Rezerv(
                ad=s.ad,
                telefon=s.telefon,
                xidmet_kod=x.kod,
                baslama=vaxt,
                bitme=vaxt + timedelta(minutes=x.deqiqe),
                qeyd=s.qeyd,
            )
            session.add(r)
            try:
                session.commit()
                return {"ok": True, "id": r.id, "mesaj": f"Rezerv edildi: {vaxt:%d.%m.%Y %H:%M}"}
            except IntegrityError:
                # Eyni anda başqası yazılıb, baza icazə vermədi
                session.rollback()
                sonraki = bos_saatlar(session, vaxt.date(), x.deqiqe, basla=vaxt)

        # Uyğun deyil: ən yaxın boş vaxtlar
        hamisi = bos_saatlar(session, vaxt.date(), x.deqiqe)
        yaxin = sorted(hamisi, key=lambda t: abs(t - vaxt))[:3]
        teklif = sorted(set(sonraki[:1] + yaxin))
        return {
            "ok": False,
            "mesaj": "Bu vaxt uyğun deyil",
            "teklifler": [t.strftime("%H:%M") for t in teklif],
        }


# Müştərinin öz rezervlərinin vəziyyəti. Nömrə ilə telefon uyğun gəlməsə, heç nə demir
class MenimRezerv(BaseModel):
    id: int
    telefon: str = Field(max_length=20)


class MenimSorgu(BaseModel):
    rezervler: list[MenimRezerv] = Field(max_length=20)


@app.post("/my")
def my_bookings(s: MenimSorgu):
    with Session(engine) as session:
        netice = {}
        for m in s.rezervler:
            r = session.get(Rezerv, m.id)
            if r is not None and r.telefon == m.telefon:
                netice[m.id] = r.status
        return netice


# ---------- AI çat: səhifədən gələn mesajı n8n-dəki agentə ötürür ----------
N8N_CHAT = os.getenv("N8N_CHAT_URL", "http://127.0.0.1:5678/webhook/86f85f6a-02fa-4023-a9c6-3d0b8d4a7ef8/chat")


class ChatSorgu(BaseModel):
    sohbet: str = Field(min_length=1, max_length=60)
    mesaj: str = Field(min_length=1, max_length=500)


def agentden_sorus(s: ChatSorgu):
    # sessionId sayəsində agent hər müştərinin söhbətini ayrıca yadda saxlayır
    govde = {"action": "sendMessage", "sessionId": s.sohbet, "chatInput": s.mesaj}
    sorgu = urllib.request.Request(
        N8N_CHAT,
        data=json.dumps(govde).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(sorgu, timeout=60) as cavab:
            return json.loads(cavab.read())["output"]
    except (OSError, ValueError, KeyError) as xeta:
        print("n8n çat xətası:", xeta)
        raise HTTPException(status_code=502, detail="AI köməkçi cavab vermir")


@app.post("/chat")
async def chat(s: ChatSorgu):
    # 1. Tez-tez verilən sadə sualdırsa, hazır cavab Redis-dən gəlir, AI xərci olmur
    movzu = movzu_tap(s.mesaj)
    if movzu:
        cavab = await kesden_oxu(hazir_acar(movzu))
        if cavab is None:
            cavab = cavab_qur(movzu, await melumat_al())
            await kese_yaz(hazir_acar(movzu), cavab)
        print(f"[çat] hazır cavab: {movzu}")
        return {"cavab": cavab, "menbe": "hazir"}
    # 2. Qalan hər şeyə AI agent baxır
    print("[çat] AI agent")
    return {"cavab": await run_in_threadpool(agentden_sorus, s), "menbe": "ai"}


# Müştəri səhifəsi
@app.get("/")
def sehife():
    return FileResponse("index.html", headers={"Cache-Control": "no-store"})


# Admin paneli ayrıca fayldadır (admin_api.py), burada API-yə qoşulur
from admin_api import router as admin_router

app.include_router(admin_router)
