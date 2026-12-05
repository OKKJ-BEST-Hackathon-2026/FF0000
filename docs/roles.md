# Kto co robi — przewodnik krok po kroku

Ten dokument jest dla ludzi, nie dla programistów. Opisuje, czym zajmuje się każda osoba, w jakiej kolejności i jak sprawdzić, że dany krok się udał. Szczegóły techniczne (dla agentów AI) są w `context.md`.

**Aktualny podział:**

| Osoba | Rola |
|---|---|
| **A** | koordynator + meldunki dla dowódcy |
| **B** | budynek |
| **C1** | symulacja: ogień, dym, czujki (+ „silnik” spinający symulację) |
| **C2** | symulacja: drogi ewakuacji i ruch ludzi |
| **D** | ekran prezentacyjny — **wstrzymane** do decyzji zespołu (patrz na końcu) |

## Jak czytać ten dokument

- Każda osoba ma swój **moduł** — kawałek systemu, za który odpowiada. Pracujecie **równolegle**, każdy na swoim laptopie ze swoim agentem.
- Kroki wykonujecie **po kolei**. Każdy krok kończy się punktem **„Jak sprawdzić”** — nie idź dalej, dopóki sprawdzenie się nie uda.
- Fragmenty w ramkach `>` to propozycje, co napisać swojemu agentowi. Możesz je zmieniać.
- Zasada dla wszystkich: **agent opisuje → Ty akceptujesz → agent robi → Ty sprawdzasz.**

---

## Krok 0 — dla wszystkich (ok. 30 minut)

1. Zainstaluj (albo poproś agenta o pomoc): **Git**, **uv**, przeglądarkę **Chrome**.
2. Pobierz projekt i przygotuj go — najprościej powiedz agentowi:
   > Pomóż mi pobrać repozytorium `https://github.com/OKKJ-BEST-Hackathon-2026/FF0000`, zainstalować zależności przez uv i uruchomić testy. Jeśli pojawi się błąd certyfikatu, użyj opcji `--system-certs`.
3. Rozpocznij właściwą pracę od tekstu startowego (jest też w `context.md`):
   > Przeczytaj plik `context.md` i `docs/roles.md`. Jestem osobą **[A/B/C1/C2]**. Nie jestem osobą techniczną — tłumacz prostymi słowami. Zanim napiszesz kod, opisz mi, co chcesz zrobić, i poczekaj na moją zgodę. Zmieniaj tylko pliki mojego modułu.

**Jak sprawdzić:** agent uruchamia testy i widzisz wynik typu „23 passed” (wszystkie zaliczone).

### Zasady wspólne
- **Przed pracą** poproś agenta o pobranie zmian innych osób (`git pull`).
- **Po każdym udanym kroku** poproś agenta o zapisanie i wysłanie **tylko Twoich plików** na GitHuba.
- Potrzebujesz czegoś we wspólnych plikach (nowe pole w danych, nowa biblioteka)? **Nie zmieniaj sam — powiedz osobie A.**
- Co 1–2 godziny krótkie spotkanie (5 minut): co działa, co blokuje, czego potrzebuję od innych.
- Utknąłeś na dłużej niż 20 minut? Powiedz zespołowi albo poproś agenta o wyjaśnienie problemu prostymi słowami.

---

## Osoba A — koordynator i meldunki dla dowódcy

**W jednym zdaniu:** pilnujesz, żeby wszystkie części do siebie pasowały, łączysz je w całość i budujesz agenta, który przygotowuje meldunki dla dowódcy.

**Co dostarczasz:** meldunek dla dowódcy (fakty + krótki tekst od Claude) i połączony, działający system.

**Na czym możesz pracować od razu:** na przykładowej „stopklatce” pożaru (`data/demo/snapshot_example.json`) — nie musisz czekać na symulację.

> **Wstrzymane do decyzji zespołu:** czy dowódca będzie mógł zadawać agentowi pytania (czat) i jak meldunki trafią do straży (radio). Na razie **nie budujemy czatu** — tylko meldunki wysyłane przez agenta.

### Krok A1 — porządki po fundamencie
- Uzupełnij `README.md` (krótki opis projektu + jak uruchomić) i popraw wyświetlanie komunikatów programu, żeby w PowerShell nie były czerwone.
  > Uzupełnij README.md na podstawie context.md: krótki opis projektu i instrukcja uruchomienia dla osoby nietechnicznej. Zmień też w main.py wypisywanie komunikatów na zwykłe wyjście, żeby PowerShell nie pokazywał ich na czerwono.
- **Jak sprawdzić:** `uv run fireevac --ticks 2` wypisuje komunikaty zwykłym kolorem; README da się przeczytać i zrozumieć.

### Krok A2 — meldunek z faktów (bez AI)
- Program liczy z aktualnego stanu najważniejsze informacje w kolejności, jakiej chce ekspert: ilu ludzi jest w budynku i gdzie (uwięzieni!), substancje niebezpieczne, ile pomieszczeń się pali i ile jest ognisk, które wyjścia są zablokowane, które przejścia są nieprzejezdne, ile rot wysłać.
  > Zaimplementuj w agent/situation.py funkcję, która z budynku i snapshotu tworzy SituationReport (opis w context.md, sekcja 8 i 12). Zacznij od planu i poczekaj na moją zgodę.
- **Jak sprawdzić:** dla przykładowej stopklatki meldunek mówi m.in.: 7 osób w budynku, 1 osoba uwięziona w 416B (porusza się wolniej), 1 osoba nieprzytomna w 414A, ogień w 414A (1 ognisko), butla gazowa w kuchni, zablokowane wyjście do K3, nieprzejezdne 414A i KOR-2. Porównaj to ze stopklatką — liczby muszą się zgadzać.

### Krok A3 — meldunek od Claude
- Przygotuj klucz API w pliku `.env`. Agent buduje część, w której Claude dostaje fakty z kroku A2 i zamienia je w krótki meldunek (jak przez radio).
- **Ważne:** Claude **nie może wymyślać** ludzi ani miejsc. Jeśli nie ma internetu lub klucza, system podaje sam meldunek z faktów.
- Agent wysyła meldunek co kilkanaście sekund (ustawienie `agent.interval_s` w `config.yaml`).
  > Zaimplementuj metodę assess klasy ClaudeAdvisor w agent/advisor.py (z llm.py i prompts.py) zgodnie z context.md. Claude ma tylko formułować fakty z SituationReport, bez dopisywania nowych. Bez internetu ma działać wersja bez LLM. Metody answer (czat) na razie nie implementuj. Najpierw plan.
- **Jak sprawdzić:** agent pokazuje meldunek dla przykładowej stopklatki — jest krótki, po polsku i zgadza się z faktami z kroku A2.

### Krok A4 — łączenie modułów (gdy pojawiają się kolejne części)
Podłączasz w `main.py` kolejne moduły, gdy ich właściciele powiedzą, że są gotowe:
1. **Moduł B (budynek)** — program wczytuje budynek przez moduł B.
2. **Moduł C1 + C2 (symulacja)** — zamiast stopklatki leci prawdziwa symulacja.
3. **Twój agent** — meldunki co kilkanaście sekund.
4. **Ekran (D)** — gdy zespół podejmie decyzję i powstanie.
   > Podłącz w main.py [moduł] zgodnie z context.md (sekcja 7). Pokaż mi, jak to sprawdzić.
- **Jak sprawdzić:** po każdym podłączeniu `uv run pytest` przechodzi, a `uv run fireevac` pokazuje działanie nowej części.

### Stała rola A przez cały projekt
- Decydujesz o zmianach we wspólnych plikach (prośby od B, C1, C2).
- Prowadzisz krótkie spotkania i pilnujesz, żeby łączenie modułów odbywało się wcześnie.
- Prowadzicie z zespołem decyzje dotyczące ekranu i komunikacji przez radio (sekcja D).
- Na koniec organizujesz próbę generalną pokazu.

---

## Osoba B — budynek

**W jednym zdaniu:** zamieniasz plan IV piętra ze zdjęcia w dokładny „cyfrowy opis budynku”, na którym działa cały system.

**Co dostarczasz:** obraz planu i plik `data/demo/building.json` z całym piętrem (pokoje, korytarze, drzwi, klatki schodowe, wyjścia, pojemności, czujki), a na koniec — jeśli starczy czasu — automatyczne odczytywanie planu ze zdjęcia.

**Od kogo zależą inni:** symulacja (C1, C2) będzie realistyczna dopiero na Twoim pełnym piętrze. Do tego czasu pracują na małym fragmencie, który już jest w repozytorium.

### Krok B1 — dobry obraz planu (zrób to jako pierwsze!)
- Zrób zdjęcie planu **na wprost** (bez kąta, bez odblasków) albo poproś agenta o pomoc w wyprostowaniu istniejącego zdjęcia. Przytnij do samego planu. Zapisz jako `data/demo/floor_iv.png`.
- **Ten obraz ustalacie raz i go nie zmieniacie** — wszystkie położenia w opisie budynku liczone są w pikselach tego obrazu.
- **Jak sprawdzić:** pokaż obraz zespołowi — czy ściany są proste, a numery pokoi czytelne.

### Krok B2 — spis z natury
- Na kartce lub w tabeli wypisz z planu: wszystkie pokoje (numer, pojemność z nawiasu), kuchnie, magazyny, łazienki, klatki schodowe (K1–K4), wyjścia, przebieg korytarzy. Zaznacz, gdzie są drzwi.
- Długie korytarze podziel na odcinki (np. co kilka pokoi) — dzięki temu dym i ludzie będą się poruszać realistyczniej.
- **Jak sprawdzić:** druga osoba z zespołu porównuje Twój spis z planem.

### Krok B3 — opis budynku w pliku (skrzydło po skrzydle)
- Razem z agentem przepisz spis do `data/demo/building.json`. Położenie punktu na obrazie odczytasz np. w Paincie (na dole okna widać współrzędne kursora).
- Rób to **po kawałku**: najpierw jedno skrzydło, sprawdzenie, potem kolejne.
- **Ważne:** w pliku jest już fragment przy klatce K2. **Zachowaj identyfikatory**, które już są (np. `414A`, `KOR-2`, `K2`, `K3`, `D-K3`) — korzysta z nich przykładowa stopklatka i scenariusz. Jeśli musisz któryś zmienić, powiedz osobie A.
  > Pomóż mi dopisać do data/demo/building.json [skrzydło / pokoje] na podstawie mojego spisu i obrazu floor_iv.png. Zachowaj istniejące identyfikatory. Po zmianie uruchom testy.
- **Jak sprawdzić:** `uv run pytest` przechodzi (testy same wykryją np. drzwi do nieistniejącego pokoju albo brak wyjścia). Poproś agenta o prosty rysunek pomieszczeń na tle obrazu planu i porównaj.

### Krok B4 — „czytnik” budynku
- Agent tworzy w `floorplan/importer.py` prosty element, który wczytuje Twój plik i sprawdza go (nazwa ustalona: `JsonBuildingLoader`). Potem A podłącza go do programu.
  > Zaimplementuj JsonBuildingLoader w floorplan/importer.py i testy w tests/test_floorplan.py zgodnie z context.md. Najpierw plan.
- **Jak sprawdzić:** testy przechodzą; daj znać osobie A, że może podłączyć.

### Krok B5 (opcjonalny, na koniec) — automatyczny odczyt planu ze zdjęcia
- Tylko jeśli całość już działa i jest czas. Najpierw ustal z A, czy warto i jakie biblioteki dodać.
- **Jak sprawdzić:** odczytany automatycznie budynek przechodzi testy i wygląda podobnie do ręcznego.

---

## Symulacja — podział na C1 i C2

Symulacja liczy sekunda po sekundzie, co dzieje się w budynku. Dzielimy ją na dwie części, które pracują na **osobnych plikach**, więc C1 i C2 nie przeszkadzają sobie nawzajem:

| | **C1 — zagrożenie** | **C2 — ludzie i drogi** |
|---|---|---|
| Pytanie, na które odpowiada | gdzie jest ogień i dym, co jest nieprzejezdne, które czujki zadziałały? | którędy uciekać, gdzie są ludzie, kto nie zdoła wyjść? |
| Pliki | `simulation/hazards.py`, `simulation/detectors.py`, `simulation/engine.py` | `simulation/routing.py`, `simulation/crowd.py` |
| Ustawienia w `config.yaml` | `simulation.tick_s`, `simulation.fire`, `simulation.smoke` | `simulation.people`, `simulation.routing` |
| Testy | `tests/test_simulation.py` — część „zagrożenie” | `tests/test_simulation.py` — część „ludzie i drogi” (albo osobny `tests/test_crowd.py`, po uzgodnieniu z A) |

### Jak C1 i C2 się łączą (ustalcie to razem na starcie, 15 minut)

W każdym kroku czasu „silnik” (`engine.py`, właściciel C1) wywołuje części po kolei:

```
1. ogień i dym       (C1, hazards.py)    → stan każdego pomieszczenia i drzwi
2. czujki            (C1, detectors.py)  → które czujki zadziałały
3. drogi ewakuacji   (C2, routing.py)    → trasa z każdego pomieszczenia do wyjścia
4. ruch ludzi        (C2, crowd.py)      → nowe położenie i stan każdej osoby
5. stopklatka        (C1, engine.py)     → wszystko razem jako jeden snapshot
```

- **C1 przekazuje C2** stan pomieszczeń i drzwi (gdzie ogień, dym, co nieprzejezdne, co zablokowane) — w formie, która już istnieje we wspólnych definicjach (`RoomState`, `DoorState`).
- **C2 oddaje** trasy (`Route`) i ludzi (`Person`).
- Proponowane nazwy (do potwierdzenia przez C1 i C2 na starcie): w `routing.py` funkcja `compute_routes(...)`, w `crowd.py` funkcja `move_people(...)`. Gdy je ustalicie, **nie zmieniajcie ich bez rozmowy z drugą osobą.**
- Żeby nie czekać na siebie: **C2 testuje na przykładowej stopklatce**, w której ogień, dym i nieprzejezdne miejsca są już wpisane. **C1 do czasu gotowości C2** może w „silniku” zostawić ludzi na miejscach i trasy puste.

Przeczytajcie oboje `docs/expert-interview.md` (sekcje 5 i 7) — to Wasze wymagania. Wzór wyniku całej symulacji: `data/demo/snapshot_example.json`.

**Pamiętajcie:** to uproszczony model. Ma być wiarygodny na pokazie, ale nie jest prawdziwym narzędziem do oceny zagrożenia.

---

## Osoba C1 — ogień, dym i czujki

**W jednym zdaniu:** budujesz część symulacji, która liczy, jak rozchodzi się ogień i dym, które przejścia stają się nieprzejezdne i kiedy włączają się czujki, oraz „silnik”, który spina całą symulację.

**Co dostarczasz:** element `Engine` w `simulation/engine.py` (nazwa ustalona — A podłączy go do programu) oraz logikę ognia, dymu i czujek.

### Krok C1.1 — szkielet silnika: czas płynie, ludzie są na miejscach
- Symulacja startuje: rozmieszcza ludzi w pokojach (według pojemności albo scenariusza), a w każdym kroku przesuwa czas. Jeszcze bez ognia; trasy puste, ludzie stoją (to później dostarczy C2).
  > Zaimplementuj w simulation/engine.py szkielet klasy Engine (reset i step) zgodnie z context.md i podziałem C1/C2 z docs/roles.md. Na razie bez ognia i ruchu ludzi. Najpierw plan.
- **Jak sprawdzić:** agent pokazuje prosty opis: „czas 0 s, 20 osób w pokojach (tyle wynika z pojemności pokoi w przykładowym fragmencie); czas 10 s, …”. Testy przechodzą.

### Krok C1.2 — ogień
- Ogień zaczyna się w pokoju ze scenariusza i z czasem przechodzi do sąsiednich pomieszczeń przez otwarte drzwi. Pokoje z dużą ilością materiałów palnych palą się szybciej. Tempo ustawiasz w `config.yaml` (`simulation.fire`).
- **Jak sprawdzić:** po kilku minutach symulacji ogień obejmuje sensowne sąsiednie pomieszczenia, a nie „skacze” przez cały budynek.

### Krok C1.3 — dym i nieprzejezdność
- Dym rozchodzi się szybciej niż ogień, głównie korytarzami. Gdy jest go dużo, przejście staje się **nieprzejezdne**. Zablokowane drzwi ze scenariusza (np. `D-K3`) są oznaczone jako zablokowane.
- Wymaganie eksperta: jeśli pożar jest na drodze ewakuacyjnej, po **kilku minutach** przestaje się ona nadawać do ewakuacji.
- **Jak sprawdzić:** korytarz przy pożarze staje się nieprzejezdny po kilku minutach; dalsze odcinki później albo wcale.

### Krok C1.4 — czujki
- Czujki „włączają się”, gdy dotrze do nich dym lub ciepło (`simulation/detectors.py`). Kolejność włączania pokazuje kierunek dymu.
- **Jak sprawdzić:** w opisie widać, które czujki się włączyły i w jakiej kolejności — najpierw przy ognisku, potem dalej.

### Krok C1.5 — połączenie z częścią C2 i oddanie
- Gdy C2 ma gotowe trasy i ruch ludzi, wywołaj je w „silniku” (punkty 3 i 4 ze schematu wyżej).
- Uruchom scenariusz demo i sprawdźcie z C2 i zespołem, czy przebieg wygląda wiarygodnie w świetle wywiadu. Popraw liczby w `config.yaml`.
- Powiedz osobie A, że `Engine` jest gotowy do podłączenia.
- **Jak sprawdzić:** wynik po ok. 2 minutach scenariusza demo przypomina przykładową stopklatkę (`snapshot_example.json`); testy przechodzą.

---

## Osoba C2 — drogi ewakuacji i ruch ludzi

**W jednym zdaniu:** budujesz część symulacji, która wyznacza bezpieczne drogi ucieczki z każdego pomieszczenia i przesuwa ludzi — z uwzględnieniem opóźnienia reakcji, wolniej poruszających się osób i zatorów — oraz wskazuje, kto nie zdoła wyjść.

**Co dostarczasz:** funkcje w `simulation/routing.py` (trasy) i `simulation/crowd.py` (ruch ludzi), które wywołuje „silnik” C1.

**Na czym możesz pracować od razu:** na przykładowej stopklatce — jest w niej już ogień, dym, nieprzejezdny korytarz `KOR-2` i zablokowane wyjście do `K3`.

### Krok C2.1 — drogi ewakuacji
- Dla każdego pomieszczenia program wyznacza najkrótszą drogę do wyjścia (klatki schodowej). Omija przejścia nieprzejezdne i zablokowane drzwi. Jeśli bezpiecznej drogi nie ma — podaje najkrótszą, oznaczoną jako **niebezpieczna**.
  > Zaimplementuj w simulation/routing.py funkcję compute_routes zgodnie z podziałem C1/C2 z docs/roles.md i context.md (model Route). Najpierw plan.
- **Jak sprawdzić (na przykładowej stopklatce):** z `KOR-1`, `412A`, `412B` i kuchni jest bezpieczna droga do `K2`; z pokoi przy `KOR-2` i `KOR-3` (np. 416B) bezpiecznej drogi nie ma — bo `KOR-2` jest zadymiony, a wyjście do `K3` zablokowane.

### Krok C2.2 — kiedy ludzie zaczynają uciekać
- Ludzie najpierw **zwlekają**: bez ćwiczeń ewakuacyjnych kilka minut (czekają na potwierdzenie zagrożenia), po ćwiczeniach prawie od razu (ustawienie `drills_done` w scenariuszu). Bliskość dymu lub alarm przyspieszają reakcję. Czasy ustawiasz w `config.yaml` (`simulation.people`).
- **Jak sprawdzić:** w scenariuszu bez ćwiczeń ludzie przez pierwsze minuty są „nieświadomi”, z ćwiczeniami ruszają szybko.

### Krok C2.3 — ruch ludzi
- Ludzie idą swoją trasą z pomieszczenia do pomieszczenia. Osoby o ograniczonej mobilności idą wolniej. W wąskich miejscach (drzwi, klatki) tworzą się zatory. Kto dotrze do wyjścia — jest **ewakuowany**.
- **Jak sprawdzić:** agent pokazuje, jak w kolejnych sekundach osoby przechodzą przez korytarz do `K2`; osoba wolniejsza dociera później; przy wielu osobach w jednym miejscu ruch zwalnia.

### Krok C2.4 — kto nie zdoła wyjść
- Osoba bez bezpiecznej drogi jest **uwięziona**; osoba, która długo przebywa w ogniu lub gęstym dymie — **nieprzytomna**. Gdy droga się zmienia (np. dym odcina korytarz), ludzie zmieniają kierunek.
- **Jak sprawdzić:** na przykładowej stopklatce osoba w 416B wychodzi jako uwięziona; gdy w testowym wariancie odblokujesz wyjście do `K3`, ma drogę ucieczki.

### Krok C2.5 — oddanie do „silnika”
- Powiedz C1, że funkcje są gotowe; razem podłączacie je w `engine.py` (krok C1.5) i stroicie parametry.
- **Jak sprawdzić:** cała symulacja scenariusza demo pokazuje sensowny przebieg ewakuacji; testy przechodzą.

---

## Osoba D — ekran prezentacyjny (WSTRZYMANE)

**Ta część czeka na decyzje zespołu. Nie rozpoczynajcie jej, dopóki ich nie podejmiecie i nie zaktualizujemy tego rozdziału.**

Co już wiemy:
- Ekran (animacja na planie + panel) jest potrzebny **wyłącznie do prezentacji dla sędziów**.
- Komunikacja ze strażą odbywa się **przez radio**.
- **Nie budujemy** rozmowy ze stroną — ani głosowej, ani tekstowej.

Do decyzji:
1. Jak meldunki agenta trafiają do straży przez radio (np. system czyta je na głos, czy tylko pokazujemy tekst i opisujemy przekazanie radiowe na pokazie)?
2. Czy dowódca w ogóle może zadawać agentowi pytania (np. przez radio), czy agent tylko sam wysyła meldunki?
3. Kto robi ekran i kiedy — propozycja: B po skończeniu budynku; ekran musi powstać najpóźniej w połowie czasu, bo to jedyne, co zobaczą sędziowie.

---

## Jak to się łączy w czasie

| Etap | A | B | C1 | C2 |
|---|---|---|---|---|
| Start | krok 0, A1 | krok 0, B1, B2 | krok 0, uzgodnienie z C2, C1.1 | krok 0, uzgodnienie z C1, C2.1 |
| Praca równoległa | A2, A3 | B3, B4 | C1.2–C1.4 | C2.2–C2.4 |
| Łączenie | podłącza B, potem symulację, potem agenta | sprawdza budynek w symulacji | C1.5 (z C2) | C2.5 (z C1) |
| Finał | próba generalna | ekran? (decyzja D) | strojenie | strojenie |

**Kto na kogo czeka:**
- **Nikt nie czeka na start** — każdy ma przykładowe dane.
- **C1 i C2** uzgadniają na starcie, jak łączą swoje części (15 minut), potem pracują osobno i spotykają się przy kroku C1.5 / C2.5.
- **Pełna symulacja na całym piętrze** wymaga budynku od **B**.
- **Ekran (D)** — po decyzjach zespołu.
