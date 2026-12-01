# Min Form

Personlig app för träning, kost och hälsa. Installeras på telefonen från webbsidan via "Installera app" i Chrome.

All träning- och kostdata sparas bara på telefonen, aldrig i det här projektet. Ta säkerhetskopior via Mer → Säkerhetskopiering och data.

---

## Förvaltning

Det här avsnittet är skrivet för den som ändrar i appen, oftast en AI. Regler och begrepp finns i [RULES.md](RULES.md) och testfallen i [TESTS.md](TESTS.md). Vilka uppgifter som läses och varför står i [integritet.html](integritet.html). Ändringshistoriken är git-loggen: ett commitmeddelande per version.

### Syfte och ägarskap

Appen är byggd för en person och används även av en testare. Behovsägaren beskriver behov och godkänner ändringar. AI skriver kod, tester och dokumentation. Varje användare äger sina egna data, nycklar och kopplingar: ett eget Google-konto med eget Apps Script, en egen AI-nyckel och eventuellt en egen Nightscout. Det finns ingen gemensam server.

### Arkitektur

| Fil | Innehåll |
|---|---|
| `index.html` | Hela appen: HTML, CSS (ljust tema och sedan genererade regler för mörkt läge, `#darkcss`) och JavaScript (cirka 600 funktioner) |
| `sw.js` | Service worker. Hämtar först från nätet och faller tillbaka på cachen. Cachenamnet följer versionen. |
| `livsmedel.js` | Livsmedelsverkets livsmedelsdatabas (CC BY 4.0) |
| `exercise-info*.js`, `img/` | Övningsbeskrivningar och bilder (free-exercise-db, public domain) |
| `google-health/` | Apps Script (`Kod.gs`, `appsscript.json`) som varje användare kör i sitt eget Google-konto |
| `integritet.html` | Integritetssida, krävs för Googles OAuth-granskning |
| `tests/` | Körbara regressionstester. Ingår inte i appen eller i cachen. |

Appen ligger på GitHub Pages och publiceras direkt från `main`. Det finns ingen byggprocess.

### Dataflöden

```
Telefonen (localStorage + IndexedDB)
 ├─ db (minform_v01) ── säkerhetskopia (JSON) ──► fil som användaren sparar själv
 ├─► AI-leverantör (Anthropic/OpenAI) med användarens nyckel: sammanfattning av träning och dagsform, foton på mat vid avläsning
 ├─◄ eget Apps Script ◄─ Google Health API v4 (vilopuls, HRV, sömn och sömnfaser, steg, klockpass)
 ├─◄ egen Nightscout (/api/v1/entries.json): blodsocker, bara läsning
 └─◄ Open Food Facts (streckkod)
```

Lokal lagring betyder inte att inget skickas ut. Text skickas till AI-leverantören när användaren ber om ett AI-svar, och den sammanfattningen kan innehålla träning, dagsform och blodsocker i efterhand. Nycklar och adresser ligger i egna nycklar i localStorage och tas aldrig med i säkerhetskopian (se RULES.md, G3).

### Versioner och publicering

1. Ändra `index.html` och höj versionen på **tre** ställen: texten `Min Form X.Y.Z<`, `window.MF_VER` och `CACHE` i `sw.js`. Annars får telefonen ingen uppdateringsbanner.
2. Kör `python3 tests/run_tests.py`. Lägg till ett testfall för varje rättat fel.
3. Uppdatera RULES.md och TESTS.md om regler eller samband har ändrats.
4. Kontrollera att inga personuppgifter, hälsovärden, nycklar eller privata adresser finns i ändringen.
5. Commit med meddelandet `Min Form X.Y.Z: vad som ändrats`, och push till `main`. Sidan uppdateras inom någon minut.

**Återgå till tidigare version:** `git revert <commit>` och push, eller återställ `index.html` och `sw.js` från en tidigare commit och höj versionen. Användarnas data påverkas inte av att koden byts.

### Reservrutiner och återställning av data

- **Automatiska kopior i telefonen:** en daglig kopia (de 7 senaste sparas) och en kopia före import, återställning och borttagna pass (de 5 senaste sparas). De ligger i IndexedDB (`minform_snapshots`) och återställs under Mer → Säkerhetskopiering och data. De försvinner om webbläsardatan rensas.
- **Egen säkerhetskopia:** en JSON-fil som exporteras eller delas från samma meny och läses in där. Den är det enda skyddet mot förlorad telefon eller rensad webbläsare.
- **Efter återläsning på ny telefon:** AI-nyckel, Google-skriptets adress och nyckel samt Nightscout-adress måste anges på nytt.
- **Om en koppling slutar fungera** fortsätter appen att fungera med manuell inmatning. Dagsform, sömn och pass kan alltid läggas in för hand.

### Integrationer

**Google Health (klockdata)**
- *Ansvar:* användaren. Användaren har ett eget Google Cloud-projekt med OAuth-klient och ett eget Apps Script som publicerats som webbapp.
- *Typiska fel:*
  - OAuth-appen är kvar i läget *Testing*. Då går inloggningen ut efter 7 dagar (`invalid_grant`). Lösning: publicera appen ("In production") och kör sedan `resetAuth` och `setup` igen.
  - Behörigheten `script.external_request` föll bort vid det detaljerade samtycket. Det syns som ett UrlFetchApp-fel. Lösning: ta bort appens åtkomst under Google-kontots "Tredjepartsappar och tjänster", kör `resetAuth` och `setup`, godkänn **alla** rutor och skapa en ny version av distributionen.
  - Ingen data för natten än. Appen försöker igen var 45:e minut.
- *Felsökning:* ⌚-raden visar felet på klarspråk och datum för senaste data. "↻ Hämta nu" hämtar direkt.

**Nightscout (blodsocker, valfritt)**
- *Ansvar:* användaren. Användaren har en egen Nightscout, till exempel hos en gratistjänst som somnar vid inaktivitet, plus en tjänst som håller den vaken.
- *Typiska fel:*
  - Användaren har bytt lösenord hos sensortillverkaren, så Nightscout får inga nya värden. Lösning: uppdatera bryggans lösenord (miljövariabel) i Nightscout-värden.
  - Tjänsten som håller Nightscout vaken har stängts av efter upprepade timeouts. Lösning: slå på den igen och peka på `/api/v1/status`.
  - Dataformatet har ändrats. Appen tolkar flera tidsformat (T13).
- *Felsökning:* appen visar tid och datum för senaste värdet och säger tydligt när Nightscout inte har fått nya värden (T14).

**AI (Anthropic eller OpenAI)**
- *Ansvar:* användaren, med egen nyckel och egen kostnad.
- *Typiska fel:* ogiltig nyckel, slut på krediter eller tillfälligt fel hos leverantören. Felet visas i AI-rutan. Resten av appen påverkas inte, eftersom progression och dagsform är regelstyrda.
- *Gränser:* säkerhetsinstruktionen (`COACH_SAFE`) skickas med varje coachanrop (RULES.md, G1–G2).

**Open Food Facts och Livsmedelsverket:** öppna data utan nyckel. Om streckkodssökningen inte svarar kan livsmedel sökas i den inbyggda databasen eller läggas in för hand.

### Kända avvikelser mellan dokumentation och kod

- `integritet.html` (senast uppdaterad 19 oktober 2026) nämner sömnens längd men inte sömnfaser och dagliga steg, som `Kod.gs` v4 också läser. Sidan bör uppdateras när användaren har godkänt det.
