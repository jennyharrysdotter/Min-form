# Min Form – regler och begrepp

Den här filen beskriver vad appen ska göra och hur delarna hänger ihop. Den är skriven för den som ändrar i appen, oftast en AI. Läs den före varje ändring av logik och uppdatera den i samma ändring.

**Statusfältet i tabellerna**
- **Kod**: funktionen i `index.html` där regeln finns. *Saknas* betyder att regeln är avsedd men inte byggd.
- **Test**: ett ID i [TESTS.md](TESTS.md) när ett körbart test finns, *manuellt* när regeln bara har prövats i verklig användning, och *ej testad* när ingen har kontrollerat den.

Att en regel står här betyder inte att den är verifierad. Det är bara testkolumnen som säger det.

## 1. Absoluta gränser

Gränserna gäller oavsett vad som efterfrågas. En ändring som bryter mot någon av dem görs inte.

| # | Gräns | Kod | Test |
|---|---|---|---|
| G1 | Appen ger aldrig råd om insulin, dosering eller behandling. | `COACH_SAFE`, `aiBase` | T22 |
| G2 | Blodsockerhistoriken är en avsedd del av analysen. Den skickas till coachen, passanalysen och dynamiska pass (`bgAi`), så att AI:n kan se mönster, till exempel svajigt eller högt blodsocker kring vissa pass. Enligt nuvarande instruktion (`COACH_SAFE`) beskrivs mönstren i efterhand, och AI:n väljer inte typ av träning idag enbart utifrån blodsocker. Rad 3.40.8 tog felaktigt bort blodsocker ur passförslagen. Det återställdes i 3.40.9. | `bgAi`, `aiTrainingContext`, `COACH_SAFE`. Regelmotorn (`smartPlanCalc`) läser inte blodsocker. | T22, T25. Ej testat hur AI:n använder uppgifterna. |
| G3 | Nycklar, tokens och adresser till kopplingar finns bara i telefonen. De följer aldrig med i säkerhetskopior och hamnar aldrig i repot. | `exportData`/`shareBackup` exporterar bara `db` | T19 |
| G4 | Repot är publikt. Det får inte innehålla hälsodata, personuppgifter, nycklar, privata adresser eller skärmbilder med sådant. Testdata är alltid påhittad. | Rutin | Granskas vid varje commit |
| G5 | Användarens data sparas lokalt. Den skickas bara till tjänster som användaren själv har kopplat och angett nyckel för. | Se README, dataflöden | Manuellt |
| G6 | Rekommendationer om vikt och reps ska vara förutsägbara och ska kunna förklaras. De tas fram av regler, inte av AI. | `smartPlanCalc` | T04–T07 |

## 2. Begrepp och enheter

| Begrepp | Betydelse |
|---|---|
| **Pass** | En post i `db.history`, med datum, namn och övningar (`entries`). Varje övning har set med `kg`, `reps` och `done`. |
| **Aktivitet** | Löpning, promenad och liknande i `db.activities`. Kommer från klockan eller läggs in för hand. Räknas inte som styrkepass. |
| **Kg för hantelövningar** | Vikten anges **per hantel**. Volymen räknas med båda hantlarna (×2) för övningar där båda armarna eller benen arbetar samtidigt. Enarms- och enbensövningar räknas inte ×2. |
| **0 kg** | Kroppsvikt, eller en övning utan vikt. Följs upp med reps och är giltigt i historiken. |
| **Tidsövning** | En övning med sekunder eller minuter som mål, till exempel plankan (`isTimed`). |
| **Repintervall** | Text som "8–10". Standardintervallet är 8–10 (`repRange`). |
| **Dagsform** | `tired` / `normal` / `fresh`. Bygger på egen känsla och klockans värden (avsnitt 4.2). |
| **Readiness ≈ / sömnpoäng ≈** | Appens egna uppskattningar när Google inte levererar något värde. De visas med ≈ och kan skilja sig från klockans siffror. |
| **Set per muskelgrupp** | Antal utförda set. En huvudmuskel räknas som 1 och en stödmuskel som 0,5. |
| **Muskelgrupper (MG)** | Bröst, Rygg, Axlar, Biceps, Triceps, Framsida lår, Baksida lår, Säte, Vader, Bål. Magmusklerna ingår i Bål. |
| **Utrustning** | `db` (hantlar), `kb` (kettlebell), `bar` (skivstång), `smith`, `machine`, `cable`, `bw` (kroppsvikt), `band`. |
| **Moduler** | Delar som kan stängas av under Mer: `watch` (klockdata), `bg` (blodsocker), `fluid` (vätska). |
| **Coachens dagsråd** | AI-text för dagen i `db.coachDay`. Kan göras om till ett dynamiskt pass. |
| **Dynamiskt pass** | AI-genererat pass inom ramar som regler sätter: variationsmönster, fokus och utrustning. |

## 3. Var informationen finns

Varje uppgift har en enda källa. Andra funktioner läser därifrån och har ingen egen kopia.

| Information | Källa | Ägare | Med i säkerhetskopia |
|---|---|---|---|
| Träning, kost, vätska, kropp, mål, mallar, egna övningar, dagsform, val av utrustning och muskler | `localStorage.minform_v01` (`db`) | Användaren | Ja |
| Tema och moduler | `minform_prefs` | Användaren | Nej |
| AI-nyckel och leverantör | `minform_ai` | Användaren | **Nej** |
| Adress och token till Nightscout | `minform_ns` | Användaren | **Nej** |
| Skriptadress och nyckel till Google Health, samt status för senaste hämtningen | `minform_gh` | Användaren | **Nej** |
| Teknisk logg, metadata, väckning | `minform_log`, `minform_meta`, `minform_wake`, `minform_skipwelcome` | Appen | Nej |
| Vilopuls, HRV, sömn, steg, klockpass | Google Health, via användarens eget Apps Script, sparas i `db.wellness` och `db.activities` | Google-kontot. Appen har en kopia. | Ja (kopian) |
| Blodsocker | Användarens Nightscout. Läses vid visning och sparas inte i historiken. | Nightscout | Nej |
| Livsmedel | `livsmedel.js` (Livsmedelsverket, CC BY 4.0) och Open Food Facts (streckkoder) | Extern | – |
| Övningsbilder och övningsbeskrivningar | `img/`, `exercise-info*.js` (free-exercise-db, public domain) | Extern | – |

## 4. Regler

### 4.1 Progression (`smartPlanCalc`)

| Regel | Kod | Test |
|---|---|---|
| Vikten höjs ett steg när alla set, eller minst 2 av 3, når toppen av repintervallet. Därefter börjar man om på intervallets botten. | `smartPlanCalc` | T04 |
| Kändes det "lätt" och var man högst en rep under toppen höjs vikten. Annars siktar man på toppen av intervallet. | `smartPlanCalc` | ej testad |
| Kändes det "tungt" och man kom under målet sänks vikten ett steg. Kändes det tungt men man nådde målet behålls vikt och reps. | `smartPlanCalc` | ej testad |
| Kom man under målet utan att markera "tungt" behålls vikten med sikte på intervallets botten. Händer det två pass i rad sänks vikten ett steg. | `smartPlanCalc` | ej testad |
| Har repmålet ändrats mycket sedan förra gången räknas vikten om från uppskattat 1RM (×0,95). | `smartPlanCalc`, `e1rm` | ej testad |
| Annars läggs en rep till. | `smartPlanCalc` | T05 |
| Övningar med 0 kg följs upp med reps, aldrig med vikt. | `smartPlanCalc` | T07 |
| Assisterade övningar fungerar omvänt: mindre hjälp betyder framsteg. | `smartPlanCalc` | ej testad |
| Sliten dag: ingen ökning. Vikten sänks till närmaste steg som är minst 5 % lättare, högst 16 %. Den sänks aldrig två gånger. Finns inget sådant steg behålls vikten med färre reps. | `smartPlanCalc`, `wNearestBelow` | T06 |
| Pigg dag: en extra rep bara när repsen annars skulle stå still. Annars ges bara ett tips. Den extra repen läggs aldrig ovanpå den vanliga ökningen. | `smartPlanCalc` | T05 |

### 4.2 Viktsteg och utrustning

| Regel | Kod | Test |
|---|---|---|
| Utrustningen bestäms i den här ordningen: användarens eget val (`db.exEquip`), sedan stationer, sedan namnet. | `equipOf`, `setEquip` | T08, T09 |
| Bulgarian/split squat, utfall, step-up, farmer walk, bicepscurl, curl med vrid, sidolyft, framlyft, omvända flyes och kickback räknas som hantelövningar, om inte namnet säger stång, ez, smith, maskin, kabel, kroppsvikt eller band. | `equipOf` | T08 |
| Steg för hantlar och kettlebell: en lista som också innehåller vikter användaren själv har loggat (`dbSteps`, `kbSteps`). | `wStep` | T06 |
| Andra steg: 2,5 kg. Benövningar med stång, smith eller maskin går i steg om 5 kg, utom när målet är fettminskning. | `wStep` | T06 |
| Hantelpar (`isDbPair`): rubriken "kg/hantel", råd i "kg per hantel", volymen ×2. Enarms- och enbensövningar och koncentrationscurl räknas inte som par. | `isDbPair`, `sessionVolume` | T08 |
| AI:n får veta att hantelvikter anges per hantel. | `aiBase` | T08 |

### 4.3 Dagsform och klockvärden

| Regel | Kod | Test |
|---|---|---|
| Dagsformen är den mest försiktiga av egen känsla och klockans värde. | `dayForm` | ej testad |
| Från klockan: readiness under 30 ger `tired`, 65 eller mer ger `fresh`. | `watchForm` | ej testad |
| Dålig sömn (poäng under 60 eller mindre än 6 timmar) gör att dagsformen högst kan bli `normal`. | `watchForm` | ej testad |
| Egen readiness kräver minst 3 tidigare nätter som baslinje. Rutan visar "Beräknas efter 4 nätter (n av 4)" tills den finns. | `estReadyHeur`, `readyHint` | T23 |
| Kalibrering mot riktiga readiness-värden kräver minst 30 dagar. | `trainReady` | ej testad |
| Egen sömnpoäng ≈ (0–100): längd 50 poäng (full poäng vid 8 h, poäng från 3 h), andel djupsömn+REM 25 poäng, återhämtning 25 poäng (vaken tid och insomningstid). Den justeras mot riktiga poäng om minst 3 finns, högst ±15. | `estSleepRaw`, `estSleep` | T15 (finns, 1–100) |
| En sömnpoäng som visas är alltid nattens egen poäng, aldrig en gammal. | `ghLine`, `sleepHint` | manuellt |

### 4.4 Hämtning av klockdata (`ghDue`, `ghSync`)

| Regel | Kod | Test |
|---|---|---|
| Första hämtningen för dagen sker tidigast kl 05. | `ghDue` | ej testad |
| Saknas nattens data hämtas den igen var 45:e minut. | `ghDue` | ej testad |
| Annars hämtas data igen efter 30 minuter, från kl 06. | `ghDue` | T16 (gäller bara om testet körs efter kl 06) |
| "↻ Hämta nu" hämtar alltid direkt. | `ghTap` | manuellt |
| Skriptet kan svara `ok:true` och ändå ha fel i `errors[]`. De felen visas på klarspråk, till exempel att inloggningen gått ut. | `ghWarnText`, `ghLine` | T15 |

### 4.5 Blodsocker

| Regel | Kod | Test |
|---|---|---|
| Visas bara när modulen `bg` är på. Den är på som standard om en Nightscout-adress finns. | `modDefault`, `nsCfg` | T18 |
| Appen väljer det senaste värdet oavsett tidsformat (mills, date, dateString eller sysTime, i sekunder eller millisekunder) och posttyp. | `nsT`, `nsGet` | T13 |
| Är värdet äldre än 20 minuter räknas det som gammalt (`bgStale`). Är det äldre än 60 minuter visas tid och datum och ett tydligt besked om att Nightscout inte har fått nya värden. | `bgStale`, `bgHtml` | T14 |
| Blodsockret i passhistoriken är beskrivande och syns även på hopfällda pass. | `bgBlock` | manuellt |

### 4.6 Övrigt

| Regel | Kod | Test |
|---|---|---|
| Vätskemål: 30 ml per kg kroppsvikt, avrundat, mellan 1500 och 3000 ml. +500 ml på dagar med pass eller en aktivitet på minst 30 minuter. | `fluidTarget` | ej testad |
| Veckans styrkepass räknas från måndag till och med idag. | `weekStatus`, `wkStartDs` | T03 |
| Ett rekord som är minst 2,2 gånger medianen och minst 10 kg över den markeras ⚠️ och kan rättas eller tas bort. Det kräver minst 4 loggade set. | `pbOdd`, `pbEdit`, `pbDel` | T17 |
| Övningar som appen inte känner igen räknas inte i statistiken per muskelgrupp. De listas så att användaren kan ange muskler (`db.exMuscles`), och då räknas även tidigare pass. | `musclesOf`, `mgUnknown`, `musSave` | T10 |
| Ett sparat pass kan redigeras. Ett nytt set ärver vikt och reps från setet före. Det egna passet töms när det sparats som mall. | `libEdit`, `leSave`, `adjustSets`, `saveAsPass` | T21 |
| Mörkt läge: ljust är standard. Det går att välja mörkt eller att följa telefonen. | `themeApply`, `setTheme` | T20 |

## 5. Hur funktionerna påverkar varandra

Det är här följdfel har uppstått. Kontrollera berörda rader vid varje ändring.

| Källa | Påverkar | Tidigare fel |
|---|---|---|
| **Önskemål om pass** (fritext) | Dynamiskt pass. Utrustning som nämns i önskemålet är ett krav: bara den, plus kroppsvikt, får användas (`wishEquip`, `eqOk`). Föreslår AI:n annan utrustning ber appen om ett nytt förslag, och övningar som fortfarande bryter mot kravet tas bort. "Maskiner" omfattar maskiner och kabel, men inte smithmaskin. "Utan/inte X" utesluter X. Önskemålet går före coachens dagsråd, som går före variationsmönstret. Fokus (`passFocus`) ger mönster per hel kropp, överkropp eller underkropp, och ett efterfilter (`focusOk`) tar bort fel övningar. | 3.40.3: mönster A tvingade in en benövning i ett överkroppspass (T11). 3.40.8: smithmaskin föreslogs fast den inte valts, eftersom prompten själv gav smithmaskin som exempel (T24). |
| **Variation i dynamiska pass** | Fem mönster (A–E) per fokus. Mönstret byts vid varje nytt förslag (`varyPick`, räknare `db.varyN`), även vid "Ge ett annat förslag". Förslaget jämförs med de tre senaste passen och med förra förslaget (`varyNames`). Upprepas fler än 2 övningar ber appen om nya, även när önskemål finns, utom för övningar som önskemålet nämner. Övningslistan skickas i slumpad ordning (`shuffleArr`). | 3.41: passen blev nästan likadana. Mönstret följde veckans passnummer, kontrollen kördes bara utan önskemål och listan låg i fast ordning (T26). |
| **Coachens dagsråd** | Dynamiskt pass (`coachToday` i prompten), knappen "Gör passet som coachen föreslår", vilodagar (`coachIsRest`). | 3.39: coachen och det dynamiska passet gav olika förslag (T12) |
| **Dagsform** | `smartPlanCalc`, dagens råd, coachen och dynamiskt pass. | 3.37.1: pigg dag gav dubbel rep (T05) |
| **Utrustning** | Viktsteg, rubriken kg/hantel, volym, etiketter, sortering, uppvärmning och AI-texter. | 3.40.4–3.40.6: hantelövningar kändes inte igen (T08) |
| **Muskelgrupper** | Statistik per muskelgrupp, coachen och fokusfiltret för dynamiska pass. | 3.40: okända övningar försvann ur statistiken (T10) |
| **Klockdata** | Dagsform, readiness ≈, sömnpoäng ≈, aktiviteter och veckans räkning. | 3.37.2/3.37.5: dolda fel och utebliven hämtning (T15, T16) |
| **Nightscout** | Blodsockerrutan, passhistoriken och AI-analys i efterhand (aldrig val av pass). | 3.40.2: gamla värden efter ändrat dataformat (T13) |
| **Historik och set** | Progression, PB, volym, veckans räkning och muskelstatistik. Set med 0 kg ska räknas. | 3.40.1: 0 kg föll bort (T07). 3.40.7: felregistrerat PB (T17) |
| **Moduler** | Avstängd modul ska döljas i alla vyer och ska inte påverka dagsformen. | (T18) |
