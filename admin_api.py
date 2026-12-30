# Bərbərin admin paneli: parolla giriş, rezervlər, iş günləri
import hashlib
import hmac
import os
from datetime import date, datetime, time, timedelta
from time import sleep

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from berber_api import GUN_ADLARI, IsGunu, Rezerv, Xidmet, engine, xidmetleri_oxu
from kes import kesi_sil

# Bütün ünvanlar /admin ilə başlayır
router = APIRouter(prefix="/admin", tags=["admin"])


# ---------- Giriş ----------
def nisan():
    # Paroldan düzələn gizli nişan. Brauzerdə parolun özü saxlanmır
    parol = os.getenv("ADMIN_PASSWORD")
    if not parol:
        raise HTTPException(status_code=503, detail=".env faylında ADMIN_PASSWORD yoxdur")
    return hmac.new(parol.encode(), b"berber-admin", hashlib.sha256).hexdigest()


def giris_lazim(admin: str | None = Cookie(default=None)):
    # Girişi olmayan heç kim rezervləri və telefonları görə bilməz
    if admin is None or not hmac.compare_digest(admin.encode(), nisan().encode()):
        raise HTTPException(status_code=401, detail="Əvvəl daxil ol")


class Giris(BaseModel):
    parol: str = Field(min_length=1, max_length=100)


@router.get("")
def panel():
    return FileResponse("admin.html", headers={"Cache-Control": "no-store"})


@router.post("/giris")
def giris(g: Giris, cavab: Response):
    dogru = nisan()
    if not hmac.compare_digest(g.parol.encode(), os.environ["ADMIN_PASSWORD"].encode()):
        sleep(1)  # parolu tez-tez sınamaq çətin olsun
        raise HTTPException(status_code=401, detail="Parol səhvdir")
    cavab.set_cookie("admin", dogru, httponly=True, samesite="strict", max_age=60 * 60 * 24 * 7)
    return {"ok": True}


@router.post("/cixis")
def cixis(cavab: Response):
    cavab.delete_cookie("admin")
    return {"ok": True}


# ---------- Rezervlər ----------
@router.get("/rezervler", dependencies=[Depends(giris_lazim)])
def rezervler():
    indi = datetime.now()
    # Bu günün rezervləri gün boyu görünür, 00:00-da siyahıdan özü çıxır.
    # Bazadan silinmir: keçmiş rezervlər tarixçə kimi qalır
    gunun_evveli = indi.replace(hour=0, minute=0, second=0, microsecond=0)
    with Session(engine) as session:
        siyahi = session.execute(
            select(Rezerv, Xidmet.ad)
            .join(Xidmet, Xidmet.kod == Rezerv.xidmet_kod)
            .where(Rezerv.status == "aktiv", Rezerv.baslama >= gunun_evveli)
            .order_by(Rezerv.baslama)
        ).all()
        return [
            {
                "id": r.id,
                "ad": r.ad,
                "telefon": r.telefon,
                "xidmet": xidmet,
                "baslama": r.baslama.strftime("%Y-%m-%dT%H:%M"),
                "bitme": r.bitme.strftime("%H:%M"),
                "qeyd": r.qeyd,
                "bitib": r.bitme <= indi,
                "yeni": not r.gorulub and r.bitme > indi,
            }
            for r, xidmet in siyahi
        ]


class Gorulenler(BaseModel):
    idler: list[int] = Field(max_length=500)


@router.post("/goruldu", dependencies=[Depends(giris_lazim)])
def goruldu(g: Gorulenler):
    with Session(engine) as session:
        session.execute(update(Rezerv).where(Rezerv.id.in_(g.idler)).values(gorulub=True))
        session.commit()
    return {"ok": True}


@router.post("/rezervler/{rezerv_id}/legv", dependencies=[Depends(giris_lazim)])
def legv(rezerv_id: int):
    with Session(engine) as session:
        r = session.get(Rezerv, rezerv_id)
        if r is None or r.status != "aktiv":
            raise HTTPException(status_code=404, detail="Belə aktiv rezerv yoxdur")
        # Sətir silinmir, yalnız statusu dəyişir. Həmin saat yenidən boş olur
        r.status = "legv"
        session.commit()
    return {"ok": True}


# ---------- İş günləri ----------
class IsGunuSorgu(BaseModel):
    isleyir: bool
    acilis: time
    baglanis: time
    nahar_bas: time | None = None
    nahar_son: time | None = None


@router.get("/is-gunleri", dependencies=[Depends(giris_lazim)])
def is_gunleri():
    def yaz(t):
        return t.strftime("%H:%M") if t else None

    with Session(engine) as session:
        return [
            {
                "gun": g.gun,
                "isleyir": g.isleyir,
                "acilis": yaz(g.acilis),
                "baglanis": yaz(g.baglanis),
                "nahar_bas": yaz(g.nahar_bas),
                "nahar_son": yaz(g.nahar_son),
            }
            for g in session.scalars(select(IsGunu).order_by(IsGunu.gun))
        ]


@router.put("/is-gunleri/{gun}", dependencies=[Depends(giris_lazim)])
def is_gunu_deyis(gun: int, s: IsGunuSorgu):
    if s.acilis >= s.baglanis:
        raise HTTPException(status_code=422, detail="Bağlanış açılışdan sonra olmalıdır")
    if (s.nahar_bas is None) != (s.nahar_son is None):
        raise HTTPException(status_code=422, detail="Naharın başlanğıcını və sonunu yaz")
    if s.nahar_bas and not (s.acilis <= s.nahar_bas < s.nahar_son <= s.baglanis):
        raise HTTPException(status_code=422, detail="Nahar iş saatlarının içində olmalıdır")

    with Session(engine) as session:
        g = session.get(IsGunu, gun)
        if g is None:
            raise HTTPException(status_code=404, detail="Belə gün yoxdur")
        for ad, deyer in s.model_dump().items():
            setattr(g, ad, deyer)
        session.commit()
        kesi_sil()  # AI və hazır cavablar yeni saatları desin

        # Əvvəl yazılmış, amma yeni saatlara düşməyən rezervlər (özləri ləğv olunmur)
        gelecek = session.scalars(
            select(Rezerv).where(Rezerv.status == "aktiv", Rezerv.baslama >= datetime.now())
        ).all()
        kenarda = 0
        for r in gelecek:
            if r.baslama.isoweekday() != gun:
                continue
            bas, son = r.baslama.time(), r.bitme.time()
            naharda = s.nahar_bas is not None and bas < s.nahar_son and son > s.nahar_bas
            if not s.isleyir or bas < s.acilis or son > s.baglanis or naharda:
                kenarda += 1
    return {"ok": True, "kenarda": kenarda}


# ---------- Qiymətlər ----------
class XidmetSorgu(BaseModel):
    qiymet: float = Field(gt=0, le=1000)
    deqiqe: int = Field(ge=5, le=240)


@router.get("/xidmetler", dependencies=[Depends(giris_lazim)])
def xidmetler():
    return xidmetleri_oxu()  # panel həmişə bazanın özünü göstərir


@router.put("/xidmetler/{kod}", dependencies=[Depends(giris_lazim)])
def xidmet_deyis(kod: str, s: XidmetSorgu):
    with Session(engine) as session:
        x = session.get(Xidmet, kod)
        if x is None:
            raise HTTPException(status_code=404, detail="Belə xidmət yoxdur")
        x.qiymet = s.qiymet
        x.deqiqe = s.deqiqe
        session.commit()
    kesi_sil()  # köhnə qiymət keşdə qalmasın
    return {"ok": True}


# ---------- Günün xülasəsi (LangChain) ----------
@router.get("/xulase/{gun}", dependencies=[Depends(giris_lazim)])
def gun_xulasesi(gun: date):
    evvel = datetime.combine(gun, time.min)
    indi = datetime.now()
    with Session(engine) as session:
        siyahi = session.execute(
            select(Rezerv, Xidmet)
            .join(Xidmet, Xidmet.kod == Rezerv.xidmet_kod)
            .where(
                Rezerv.status == "aktiv",
                Rezerv.baslama >= evvel,
                Rezerv.baslama < evvel + timedelta(days=1),
            )
            .order_by(Rezerv.baslama)
        ).all()
        g = session.get(IsGunu, gun.isoweekday())
        # Bu gün üçün yalnız günün qalan hissəsinə baxırıq
        basla = max(datetime.combine(gun, g.acilis), indi)
        is_vaxti = f"{basla:%H:%M}-{g.baglanis:%H:%M}"
        if g.nahar_bas and datetime.combine(gun, g.nahar_son) > basla:
            is_vaxti += f", nahar {g.nahar_bas:%H:%M}-{g.nahar_son:%H:%M}"
        # Ad və telefon AI-a göndərilmir
        setirler = "\n".join(
            f"- {r.baslama:%H:%M}-{r.bitme:%H:%M}, {x.ad}" + (f", qeyd: {r.qeyd}" if r.qeyd else "")
            for r, x in siyahi
            if r.bitme > indi  # bitmiş rezervləri AI-a göndərmirik
        )
        bitib = sum(r.bitme <= indi for r, _ in siyahi)
        # Sayı və gəliri AI yox, proqram hesablayır
        say, gelir = len(siyahi), float(sum(x.qiymet for _, x in siyahi))
    if not say:
        raise HTTPException(status_code=404, detail="Bu gün üçün rezerv yoxdur")
    cem = {"say": say, "bitib": bitib, "gelir": gelir}
    if bitib == say:  # hamısı bitibsə, AI-ı boş yerə çağırmırıq
        return {**cem, "xulase": "Bu gün üçün qalan rezerv yoxdur.", "diqqet": []}
    if not os.getenv("GROQ_API_KEY"):
        raise HTTPException(status_code=503, detail=".env faylında GROQ_API_KEY yoxdur")
    try:
        from xulase import xulase_yaz

        x = xulase_yaz(f"{gun}, {GUN_ADLARI[gun.weekday()]}", is_vaxti, setirler)
    except ImportError:
        raise HTTPException(status_code=503, detail="LangChain qurulmayıb: pip install -r requirements.txt")
    except Exception as xeta:  # açar səhvi, limit, internet və ya səhv formalı cavab
        print("Xülasə xətası:", type(xeta).__name__, xeta)
        raise HTTPException(status_code=502, detail="AI xülasəni yaza bilmədi, bir az sonra yenidən yoxla")
    return {**cem, "xulase": x.xulase, "diqqet": x.diqqet[:3]}
