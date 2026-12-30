# Tez-tez verilən sadə suallara AI-ı çağırmadan cavab.
# Sual Azərbaycan hərfləri ilə də, onlarsız da yazıla bilər: "neçəyədir" = "neceyedir"

HERFLER = str.maketrans("əıöüğşçƏIİÖÜĞŞÇ", "eiougsceiiougsc")

MOVZULAR = {
    "qiymet": ["qiymet", "neceye", "necedi", "nece manat", "nece azn", "ne qeder pul"],
    "unvan": ["unvan", "harada", "hardadi", "hardasiz", "hardasiniz", "yeriniz", "lokasiya", "konum"],
    "saat": ["is saat", "is gun", "necede acil", "necede bagl", "nece kimi isle", "hansi gunler isle", "ne vaxt isle", "istirahet gun"],
}
# Bu sözlər varsa, sual sadə deyil: AI cavab versin
AI_LAZIM = ["yaz", "rezerv", "bos", "randevu", "sabah", "bu gun", "gelmek", "gelim", "gelsem", "endirim", "usaq", "legv", "odenis", "kart", "dayanacaq", "metro", "boya"]


def sadelesdir(metn):
    metn = metn.translate(HERFLER).lower().replace("\u0307", "")
    return " ".join("".join(h if h.isalnum() else " " for h in metn).split())


# Sualın mövzusunu tapır, əmin deyilsə None qaytarır
def movzu_tap(metn):
    s = " " + sadelesdir(metn)
    if len(s.split()) > 7 or any(h.isdigit() for h in s) or any(" " + a in s for a in AI_LAZIM):
        return None
    tapilan = [ad for ad, sozler in MOVZULAR.items() if any(" " + soz in s for soz in sozler)]
    return tapilan[0] if len(tapilan) == 1 else None


# Cavabı bazadan gələn məlumatdan qurur
def cavab_qur(movzu, melumat):
    if movzu == "qiymet":
        siyahi = ", ".join(f"{x['ad']} {x['qiymet']:g} AZN ({x['deqiqe']} dəqiqə)" for x in melumat["xidmetler"])
        return f"Qiymətlər: {siyahi}. Hansı xidmət və hansı gün üçün yazım?"
    if movzu == "unvan":
        return f"Ünvan: {melumat['unvan']} {melumat['xerite']}\nNə vaxt gəlmək istəyirsiniz?"
    # Eyni saatla işləyən ardıcıl günləri birləşdirir
    qruplar = []
    for setir in melumat["is_saatlari"]:
        gun, vaxt = setir.split(": ", 1)
        if qruplar and qruplar[-1][2] == vaxt:
            qruplar[-1][1] = gun
        else:
            qruplar.append([gun, gun, vaxt])
    yazi = " ".join(f"{a}: {v}" if a == b else f"{a} – {b}: {v}" for a, b, v in qruplar)
    return f"{yazi} Hansı gün gəlmək istəyirsiniz?"
