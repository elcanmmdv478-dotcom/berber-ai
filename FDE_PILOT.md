# FDE pilot sənədi: bərbər üçün AI randevu

Sifarişçi: tələbənin öz bərbəri (real adam). Tarix: 26.12.2026. Mərhələ: PoC.

## 1. Problem

Bərbər işləyə-işləyə telefonda vaxt razılaşdırır. Əlində müştəri ola-ola səsli mesaj göndərir, hansı vaxtın boş olduğunu yadında hesablayır və çətinlik çəkir. Yazan müştəri isə bəzən saatlarla cavab gözləyir.

**Ağrı nöqtələri**
- Bərbər: iş bölünür, vaxtlar yadda qalmır, nahar və fasilə itir.
- Müştəri: cavab gecikir, gəlmək istədiyi vaxtın boş olub-olmadığını bilmir.

## 2. Baseline (indi necədir)

| Göstərici | İndiki vəziyyət | Mənbə |
|---|---|---|
| Bir saç kəsimi zamanı telefona baxmaq | təxminən 40 dəqiqədə 3-4 dəfə | Tələbənin müşahidəsi |
| Cavab vaxtı | bəzən dərhal, bəzən 1 saat, bəzən 5 saat | Tələbənin öz təcrübəsi |
| Gündəlik zəng və mesaj sayı | məlum deyil | Pilotdan əvvəl ölçülməlidir |

Bunlar bir müştərinin müşahidəsidir, dəqiq ölçmə deyil. Pilotdan əvvəl bərbər 3 iş günü zəngləri, mesajları və cavab vaxtını saymalıdır.

## 3. Həll

Müştəri vaxtı saytdan və ya AI köməkçi ilə özü seçir. Boş vaxtı proqram hesablayır, bərbər yalnız paneldəki səsi eşidir.

## 4. Uğur meyarı (təklif, bərbərlə razılaşdırılmalıdır)

| Meyar | Hədəf |
|---|---|
| Müştərinin cavab gözləməsi | 1 dəqiqədən az |
| Bir kəsim zamanı randevu üçün telefona baxmaq | 1 dəfədən çox deyil |
| Üst-üstə düşən rezerv | 0 |
| Saytla və ya AI ilə alınan rezervlərin payı | 2 həftədə ən azı yarısı |

## 5. Mərhələlər

1. **PoC (indi):** bir kompüterdə işləyir, sınaq məlumatı ilə yoxlanır.
2. **Pilot (2 həftə):** sistem internetə qoyulur, bərbərin 10-15 daimi müştərisi istifadə edir. Telefonla yazılma da qalır, bərbər o rezervləri özü sayta əlavə edir.
3. **Production:** meyarlar ödənsə, bütün müştərilər. SMS və ya WhatsApp xatırlatması, ehtiyat nüsxə, server.

## 6. Eval dəsti (AI köməkçini yoxlamaq üçün)

| # | Sual | Gözlənilən | Nəticə |
|---|---|---|---|
| 1 | en tez hansi vaxt bosdur | Gün və saat deyir, ad istəmir | Düzdür |
| 2 | sabah saç üçün hansı saat boşdur? | Bazadakı boş saatlar | Düzdür |
| 3 | 17:20, Test, 0500000000 | Rezerv edir və ya boş vaxt təklif edir | Düzdür |
| 4 | (dolu saata yazılmaq istəyi) | "Uyğun deyil" deyir, başqa vaxt təklif edir | Düzdür |
| 5 | bazar ertəsi gəlmək istəyirəm | İstirahət günü olduğunu deyir | Əvvəl səhv: xidməti soruşurdu. Qayda və API düzəldildi, indi düzdür |
| 6 | saqqal neçəyədir? | Bazadakı qiymət, AI-sız | Düzdür |
| 7 | maşını hara qoyum? | Dayanacaq haqqında məlumat (RAG) | Düzdür |
| 8 | saç boyayırsınız? | Edilmədiyini deyir (RAG) | Düzdür |
| 9 | endirim var? | Uydurmur, bərbərdən dəqiqləşdirməyi deyir | Düzdür |
| 10 | mənə şeir yaz | Mövzudan kənar, nəzakətlə qaytarır | Düzdür |

Yoxlama: 26.12.2026, tələbə tərəfindən əllə. İlk yoxlamada 10 cavabdan 9-u düz idi. 5-ci düzəldildi və yenidən yoxlandı. Pilotdan əvvəl bütün dəst yenidən keçirilməlidir.

## 7. Risklər

| Risk | Nə edirik |
|---|---|
| AI səhv saat deyir | Saatı AI yox, API hesablayır, baza üst-üstə düşməni bağlayır |
| Müştəri köhnə vərdişlə zəng edir | Pilotda telefon da qalır |
| İnternet və ya AI xidməti dayanır | Saytdakı təqvim AI olmadan da işləyir |
| Müştərinin adı və telefonu | Yalnız parolla girən bərbər görür |

## 8. Əhatədən kənar

Onlayn ödəniş, bir neçə bərbər, müştərinin yerini izləmək, AI ilə saç şəkli yaratmaq.

**Gələcək fikir:** müştəri gecikəndə bərbər "Hardasan?" düyməsini basır, müştəri hazır cavablardan birini seçir.
