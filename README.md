# Coming Santa 🎅 — UE5 loyihasi

## 1-qadam: loyihani ochish (5 daqiqa)
1. `ComingSanta` papkasini kompyuterga ko'chiring (masalan `D:\UnrealProjects\ComingSanta`).
   **Papka yo'lida kirill harflari yoki bo'sh joy bo'lmasin.**
2. `ComingSanta.uproject` ustiga ikki marta bosing.
   - Agar sizda UE 5.5 emas, boshqa versiya bo'lsa, "Convert project" oynasi chiqadi:
     **More Options → Convert in-place** ni bosing.
   - Birinchi ochilishda shaderlar kompilyatsiyasi 10–30 daqiqa olishi mumkin — bu normal.
   - "L_SnowStreet topilmadi" degan ogohlantirish chiqsa — e'tibor bermang, xarita hali qurilmagan.

## 2-qadam: qorli ko'cha va uyni qurish (1 daqiqa)
1. Editor ichida: **Tools → Execute Python Script...**
2. `ComingSanta/Content/Python/build_snow_street.py` faylini tanlang.
3. Tayyor! Xarita avtomatik yaratilib saqlanadi: `Content/ComingSanta/Maps/L_SnowStreet`.
4. Yuqoridagi **▶ Play** tugmasini bosing — sichqoncha + WASD bilan ko'chada uchib yurasiz.

Skriptni xohlagancha qayta ishga tushirish mumkin — u faqat o'zi yasagan narsalarni almashtiradi.

## Yog'ayotgan qor ❄️
`build_snow_street.py` qorni ham avtomatik qo'shadi (`build_snowfall.py` orqali).
- Qor editorda ham yog'adi — agar ko'rinmasa, viewport'ning chap yuqorisidagi ☰ menyuda **Realtime** yoqilganini tekshiring (yoki `Ctrl+R`).
- Faqat qorni qayta yasash: **Tools → Execute Python Script...** → `build_snowfall.py`.
- Sozlash (skriptsiz): `Content/ComingSanta/Materials/M_Snowfall_Inst` ni oching:
  | Parametr | Nima qiladi |
  |---|---|
  | `FallSpeed` | Tushish tezligi (sm/s) |
  | `Sway` | Shamolda chayqalish |
  | `FlakeSize` | Parcha kattaligi |
  | `Brightness` | Yorqinlik |
- Qalinroq qor: `build_snowfall.py` boshidagi `FLAKE_COUNT` ni 30000 qiling.

## GTX 1660 uchun tavsiyalar
- Viewport'ning yuqori chap burchagida: **Settings (☰) → Engine Scalability Settings → High** (Epic emas).
- FPS'ni ko'rish: viewport'da `` ` `` (tilda) tugmasini bosib, `stat fps` yozing.
- Sekin bo'lsa: konsolga `r.ScreenPercentage 75` yozing.

## Sahnani sozlash
`build_snow_street.py` faylining boshida **SOZLAMALAR** bo'limi bor:
| O'zgaruvchi | Nima qiladi |
|---|---|
| `EXPOSURE_EV100` | Umumiy yorqinlik (-2 = yorug'roq, 0 = qorong'iroq) |
| `MOON_LUX` | Oy yorug'ligi kuchi |
| `LAMP_CANDELA` | Ko'cha chiroqlari |
| `WINDOW_GLOW` | Derazalar nuri |
| `FOG_DENSITY` | Tuman |

Ranglarni o'zgartirish: Content Browser → `ComingSanta/Materials` → masalan `MI_HouseWall` ni oching → `Color` ni o'zgartiring.

## Muammo chiqsa
**Window → Output Log** ni oching, `[ComingSanta]` yoki qizil qatorlarni nusxalab menga yuboring.
