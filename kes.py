# Redis keşi: az dəyişən məlumat (xidmətlər, qiymətlər) burada saxlanır.
# Boş saatlar QƏSDƏN keşlənmir: köhnə keş iki nəfəri eyni saata yazdıra bilərdi.
import json

import redis
import redis.asyncio as aredis
from redis.asyncio.retry import Retry as ARetry
from redis.backoff import NoBackoff
from redis.exceptions import RedisError
from redis.retry import Retry

AYAR = dict(
    host="127.0.0.1",
    port=6379,
    decode_responses=True,
    socket_connect_timeout=0.5,
    socket_timeout=0.5,
)
# Redis sönübsə, təkrar-təkrar cəhd edib müştərini gözlətmirik (retry 0)
oxu_yaz = aredis.Redis(**AYAR, retry=ARetry(NoBackoff(), 0))  # async: cavabı gözləyəndə API başqa sorğulara da baxır
silen = redis.Redis(**AYAR, retry=Retry(NoBackoff(), 0))

XIDMETLER = "berber:xidmetler"
MELUMAT = "berber:melumat2"
TTL = 60 * 60  # 1 saat. Heç kim silməsə belə, keş özü köhnəlib itir


async def kesden_oxu(acar):
    try:
        metn = await oxu_yaz.get(acar)
        return json.loads(metn) if metn else None
    except RedisError:
        return None  # Redis sönübsə, sayt dayanmır, məlumat bazadan gəlir


async def kese_yaz(acar, deyer):
    try:
        await oxu_yaz.set(acar, json.dumps(deyer, ensure_ascii=False), ex=TTL)
    except RedisError:
        pass


def hazir_acar(movzu):
    return f"berber:cavab2:{movzu}"


# Qiymət və ya iş saatı dəyişəndə çağırılır: köhnə məlumat və hazır cavablar silinir
def kesi_sil():
    try:
        silen.delete(XIDMETLER, MELUMAT, *(hazir_acar(m) for m in ("qiymet", "unvan", "saat")))
    except RedisError:
        pass
