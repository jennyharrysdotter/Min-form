# Min Form – testfall

Prioriterade regressionstest. De flesta kommer från fel som faktiskt har uppstått. Regler och begrepp finns i [RULES.md](RULES.md).

## Så körs de körbara testerna

```
pip install playwright && playwright install chromium   # första gången
python3 tests/run_tests.py            # alla
python3 tests/run_tests.py T05 T13    # valda
```

Testerna startar appen på en lokal webbserver i en vanlig Chromium-webbläsare och använder bara påhittad data. All trafik till internet blockeras. AI, Google och Nightscout byts ut mot låtsassvar. Testerna tar ungefär en minut.

**Rutin vid ändring:** kör alla tester före varje publicering. Ett väsentligt fel som rättas ska få ett nytt testfall här och, när det går, ett körbart test i `tests/run_tests.py`. Har testerna inte kunnat köras ska det framgå i redovisningen av ändringen. En testbeskrivning räknas inte som ett genomfört test.

**Senaste körning:** 2026-12-12 mot version 3.41: 26 av 26 godkända. T24 underkände 3.40.7, T25 underkänner 3.40.8 och T26 underkänner 3.40.9, alltså fångar de felen. Samma dag gjordes en kontroll av att testerna faktiskt kan upptäcka fel. Fem fel planterades i en kopia av appen (fokusfiltret, hantelpar, extra rep på pigg dag, tidsformat för blodsocker och säkerhetstexten). Testerna T05, T08, T11, T13 och T22 underkände alla fem.

## Prioritet

- **P1**: säkerhet, integritet och fel som ger fel träningsråd.
- **P2**: fel som tidigare har uppstått eller som gör att data inte syns.
- **P3**: övrigt.

## Körbara testfall

| ID | Prio | Testfall | Indata (påhittad) | Förväntat | Ursprung | Status |
|---|---|---|---|---|---|---|
| T01 | P1 | Inga dubbla funktionsnamn | `index.html` | Varje `function namn(` förekommer en gång. En dubblett skriver över den första tyst. | Patchrutinen | ✅ Godkänd |
| T02 | P1 | Appen startar och alla huvudvyer öppnas | Tom app | Inga JavaScript-fel | – | ✅ Godkänd |
| T03 | P2 | Veckans styrkepass räknas | Ett pass idag | `weekStatus().str = 1` | Veckoräkningen visade fel | ✅ Godkänd |
| T04 | P1 | Vikten höjs vid 2 av 3 set i toppen | Bänkpress 40 kg × 10, 10, 9, intervall 8–10 | Högre vikt, 8 reps | Progressionsregel | ✅ Godkänd |
| T05 | P1 | Pigg dag ger inte dubbel rep | Sidolyft 4 kg × 10 ×3, intervall 10–12, pigg | 4 kg × 11 (inte 12) | 3.37.1 | ✅ Godkänd |
| T06 | P1 | Sliten dag sänker högst ett rimligt steg | Sidolyft 4 kg och knäböj 40 kg, sliten | 4 kg behålls. Knäböj sänks 5–16 %. | Regel för sliten dag | ✅ Godkänd |
| T07 | P2 | 0 kg följs upp med reps | Benlyft 0 kg × 10 och × 8 | 0 kg × 10 och 0 kg × 9 | 3.40.1 | ✅ Godkänd |
| T08 | P1 | Hantelövningar och volym | Bulgarian split squat, curl med vrid, hantelpress 15 kg × 8, enarmsrodd, bänkpress 40 kg × 8 | db/par för de tre första. Enarmsrodd är db men inte par. Bänkpress är stång. Volym 560. AI får "per hantel". | 3.40.4–3.40.7 | ✅ Godkänd |
| T09 | P2 | Eget val av utrustning | Bulgarian split squat sätts till stång och återställs | `bar`, sedan `db` | 3.40.5 | ✅ Godkänd |
| T10 | P2 | Egna muskelgrupper | Okänd övning, 2 set, sätts till Axlar | Listas som okänd först. Därefter räknas 2 set på Axlar och den listas inte längre. | 3.40 | ✅ Godkänd |
| T11 | P1 | Önskemål om överkropp | Önskemål "Överkropp". Låtsas-AI föreslår knäböj + 4 överkroppsövningar. | Prompten förbjuder benövningar. Knäböj filtreras bort. | 3.40.3 | ✅ Godkänd |
| T12 | P2 | Coachens dagsråd blir pass | Låtsas-AI ger råd om överkropp | Knappen finns. Prompten innehåller rådet. Läget blir dynamiskt. Vilodag känns igen. | 3.39 | ✅ Godkänd |
| T13 | P1 | Senaste blodsockervärdet väljs | Fyra svar med olika tidsformat (ms, sekunder, dateString, annan posttyp). Det äldre värdet ligger först eller sist. | Det påhittade värdet 5,7 mmol/L från för 1 minut sedan i alla fall | 3.40.2 | ✅ Godkänd |
| T14 | P2 | Gammalt blodsocker | Värde från cirka 42 timmar sedan | Datum och beskedet "Nightscout har inte fått några nya värden" | 3.37.6 | ✅ Godkänd |
| T15 | P2 | Sömnfaser och felbesked från Google | Låtsat svar från skriptet med sömnfaser, sedan ett svar med `invalid_grant` | Sömnpoäng ≈ 1–100. Raden säger att inloggningen har gått ut. | 3.37, 3.37.2, 3.37.7 | ✅ Godkänd |
| T16 | P2 | Klockdata hämtas igen efter 30 minuter | Senaste hämtning 10 respektive 40 minuter sedan, natten finns | `false`, `true`. Hoppas över före kl 06. | 3.37.5 | ✅ Godkänd |
| T17 | P2 | Misstänkt PB | Curl med set på 8–10 kg och ett på 90 kg, rättat till 9 | Flaggas ⚠️. Efter rättning blir PB 10 kg. | 3.40.7 | ✅ Godkänd |
| T18 | P1 | Avstängd blodsockermodul | Modul av, Nightscout-adress finns | Ingen konfiguration och inget blodsocker i historiken | Moduler: alla användare har inte blodsockermätning | ✅ Godkänd |
| T19 | P1 | Säkerhetskopian saknar hemligheter | Påhittade nycklar och adresser | Inget av dem finns i den exporterade `db` | Gräns G3 | ✅ Godkänd |
| T20 | P3 | Mörkt läge | Ny installation, sedan valet mörkt | Ljust först, sedan mörkt | 3.38 | ✅ Godkänd |
| T21 | P2 | Sparat pass och set | Eget pass med 2 övningar | Nytt set ärver 45 kg × 8. Eget pass töms efter spara. Redigeringen sparas. | 3.36 (testarens önskemål) | ✅ Godkänd |
| T22 | P1 | Säkerhetstext i AI-instruktioner | – | Innehåller regeln om blodsocker och om insulin och dosering | Gräns G1, G2 | ✅ Godkänd |
| T23 | P3 | Readiness före baslinje | 1 natt med klockdata | "Beräknas efter 4 nätter (1 av 4)" | 3.37 | ✅ Godkänd |
| T24 | P1 | Utrustning i önskemålet är ett krav | Önskemål "Helkropp, skivstång, hantlar, kabel, kroppsvikt". Låtsas-AI föreslår knäböj i smithmaskin. | Prompten säger ENDAST de valda. Nytt försök görs. Smithmaskin tas bort, de tillåtna övningarna blir kvar. Negation ("utan smithmaskin") fungerar. | 3.40.8 | ✅ Godkänd |
| T26 | P2 | Variation i dynamiska pass | Ett pass med 4 övningar. Önskemål via knapparna. Låtsas-AI upprepar samma övningar. | Nytt försök trots önskemål. Annat mönster vid nästa förslag. Förra förslaget räknas som upprepning. Övningslistan blandas. | 3.41 | ✅ Godkänd |
| T25 | P1 | Blodsockerhistoriken når dynamiskt pass | Pass med påhittat blodsocker. Låtsas-AI nämner blodsocker. | Historiken finns i prompten och AI:ns text om blodsocker visas oförändrad. Regeln om dosering skickas med. | 3.40.9 (3.40.8 tog felaktigt bort blodsocker) | ✅ Godkänd |

## Manuella testfall

Dessa kan inte köras automatiskt, eftersom de kräver riktiga konton, en riktig telefon eller en bedömning av AI-svar. De görs efter ändringar som berör respektive del, med påhittade eller egna värden som aldrig skrivs in här.

| ID | Prio | Testfall | Förväntat | Senast prövat |
|---|---|---|---|---|
| M01 | P1 | Klockdata från eget Apps Script (riktig hämtning) | Vilopuls, HRV, sömn med sömnfaser, steg och klockpass syns samma morgon. "↻ Hämta nu" fungerar. | Verklig användning, hösten 2026 |
| M02 | P1 | Google-inloggningen har gått ut eller behörighet saknas | Klartext om felet i ⌚-raden. Återställning enligt README fungerar. | Verklig användning (två användare) |
| M03 | P1 | Riktig Nightscout | Värdet är högst några minuter gammalt och stämmer med sensorns app | Verklig användning |
| M04 | P2 | Nightscout sover eller har slutat få värden | Beskedet om gamla värden syns. Ingen gammal siffra visas som aktuell. | Verklig användning |
| M05 | P2 | Ny version på telefonen | Banner om uppdatering och rätt versionsnummer efter omladdning | Varje publicering |
| M06 | P2 | Installation som app (PWA) i Chrome | Ikon och start i helskärm. Fungerar utan nät med cachade filer. | Ej prövat sedan 3.3x |
| M07 | P1 | AI-coach och dynamiskt pass med riktig nyckel | Rådet tar hänsyn till dagsform och historik. Inga råd om dosering. Blodsocker nämns bara beskrivande. | Verklig användning |
| M08 | P2 | Matuppskattning och läsning av skärmbild med AI | Rimliga värden som går att ändra före spara | Verklig användning |
| M09 | P2 | Streckkod (Open Food Facts) | Produkten hittas och näringsvärden fylls i | Ej prövat nyligen |
| M10 | P1 | Säkerhetskopia → återläsning på ny enhet | All träning och kost tillbaka. Nycklar måste anges på nytt. | Ej prövat nyligen |
| M11 | P2 | Mörkt läge i alla vyer | Läsbar text och synliga knappar överallt | 3.38 |
| M12 | P2 | Användare utan klocka eller utan blodsockermätning | Moduler av. Inga tomma rutor och inga hänvisningar till blodsocker. | Testaren |

## Kända luckor

- Readiness under 30, sömn under 60 och regeln om två pass i rad under målet har inga körbara test ännu. Det har inte heller "lätt", "tungt", omräkning från 1RM, assisterade övningar, vätskemålet eller `ghDue` före kl 06.
- Hur varierade passen blir med riktig AI går bara att bedöma i verklig användning.
- Om AI:n faktiskt följer säkerhetsreglerna går bara att bedöma manuellt (M07). T22 kontrollerar endast att instruktionen skickas.
- Testerna körs inte automatiskt vid publicering. De körs av den som ändrar.
