# Kto co robi — przewodnik krok po kroku dla osób A, B, C i D

Ten dokument jest dla ludzi, nie dla programistów. Opisuje, czym zajmuje się każda osoba, w jakiej kolejności i jak sprawdzić, że dany krok się udał. Szczegóły techniczne (dla agentów AI) są w `context.md`.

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
   > Przeczytaj plik `context.md` i `docs/roles.md`. Jestem osobą **[A/B/C/D]**. Nie jestem osobą techniczną — tłumacz prostymi słowami. Zanim napiszesz kod, opisz mi, co chcesz zrobić, i poczekaj na moją zgodę. Zmieniaj tylko pliki mojego modułu.

**Jak sprawdzić:** agent uruchamia testy i widzisz wynik typu „23 passed” (wszystkie zaliczone).

### Zasady wspólne
- **Przed pracą** poproś agenta o pobranie zmian innych osób (`git pull`).
- **Po każdym udanym kroku** poproś agenta o zapisanie i wysłanie **tylko Twoich plików** na GitHuba.
- Potrzebujesz czegoś we wspólnych plikach (nowe pole w danych, nowa biblioteka)? **Nie zmieniaj sam — powiedz osobie A.**
- Co 1–2 godziny krótkie spotkanie (5 minut): co działa, co blokuje, czego potrzebuję od innych.
- Utknąłeś na dłużej niż 20 minut? Powiedz zespołowi albo poproś agenta o wyjaśnienie problemu prostymi słowami.

---

## Osoba A — koordynator i „mózg” dla dowódcy

**W jednym zdaniu:** pilnujesz, żeby wszystkie części do siebie pasowały, łączysz je w całość i budujesz agenta, który pisze meldunki dla dowódcy i odpowiada na jego pytania.

**Co dostarczasz:** meldunek dla dowódcy (fakty + krótki tekst od Claude), czat z dowódcą, połączony i działający system.

**Na czym możesz pracować od razu:** na przykładowej „stopklatce” pożaru (`data/demo/snapshot_example.json`) — nie musisz czekać na symulację.

### Krok A1 — porządki po fundamencie
- Uzupełnij `README.md` (krótki opis projektu + jak uruchomić) i popraw wyświetlanie komunikatów programu, żeby w PowerShell nie były czerwone.
  > Uzupełnij README.md na podstawie context.md: krótki opis projektu i instrukcja uruchomienia dla osoby nietechnicznej. Zmień też w main.py wypisywanie komunikatów na zwykłe wyjście, żeby PowerShell nie pokazywał ich na czerwono.
- **Jak sprawdzić:** `uv run fireevac --ticks 2` wypisuje komunikaty zwykłym kolorem; README da się przeczytać i zrozumieć.

### Krok A2 — meldunek z faktów (bez AI)
- Program liczy z aktualnego stanu najważniejsze informacje w kolejności, jakiej chce ekspert: ilu ludzi jest w budynku i gdzie (uwięzieni!), substancje niebezpieczne, ile pomieszczeń się pali i ile jest ognisk, które wyjścia są zablokowane, które przejścia są nieprzejezdne, ile rot wysłać.
  > Zaimplementuj w agent/situation.py funkcję, która z budynku i snapshotu tworzy SituationReport (opis w context.md, sekcja 8 i 12). Zacznij od planu i poczekaj na moją zgodę.
- **Jak sprawdzić:** dla przykładowej stopklatki meldunek mówi m.in.: 7 osób w budynku, 1 osoba uwięziona w 416B (porusza się wolniej), 1 osoba nieprzytomna w 414A, ogień w 414A (1 ognisko), butla gazowa w kuchni, zablokowane wyjście do K3, nieprzejezdne 414A i KOR-2. Porównaj to ze stopklatką — liczby muszą się zgadzać.

### Krok A3 — połączenie z Claude
- Przygotuj klucz API w pliku `.env`. Agent buduje „rozmówcę”: Claude dostaje fakty z kroku A2 i zamienia je w krótki meldunek (jak przez radio), a na pytania dowódcy odpowiada tylko na podstawie faktów.
- **Ważne:** Claude **nie może wymyślać** ludzi ani miejsc. Jeśli nie ma internetu lub klucza, system pokazuje sam meldunek z faktów.
  > Zaimplementuj klasę ClaudeAdvisor w agent/advisor.py (z llm.py i prompts.py) zgodnie z context.md. Claude ma tylko formułować fakty z SituationReport, bez dopisywania nowych. Bez internetu ma działać wersja bez LLM. Najpierw plan.
- **Jak sprawdzić:** agent pokazuje meldunek wygenerowany dla przykładowej stopklatki — jest krótki, po polsku i zgadza się z faktami. Zadaj 2–3 pytania (np. „Gdzie są ludzie do ewakuacji?”) i oceń odpowiedzi.

### Krok A4 — łączenie modułów (gdy pojawiają się kolejne części)
Podłączasz w `main.py` kolejne moduły, gdy ich właściciele powiedzą, że są gotowe:
1. **Moduł D (strona)** — jak najwcześniej, żeby D widział swoją pracę w przeglądarce na przykładowych danych.
2. **Moduł B (budynek)** — program wczytuje budynek przez moduł B.
3. **Moduł C (symulacja)** — zamiast stopklatki leci prawdziwa symulacja.
4. **Twój agent** — meldunki co kilkanaście sekund i odpowiedzi na czacie.
   > Podłącz w main.py [moduł] zgodnie z context.md (sekcja 7). Pokaż mi, jak to sprawdzić.
- **Jak sprawdzić:** po każdym podłączeniu `uv run pytest` przechodzi, a `uv run fireevac` pokazuje działanie nowej części.

### Stała rola A przez cały projekt
- Decydujesz o zmianach we wspólnych plikach (prośby od B, C, D).
- Prowadzisz krótkie spotkania i pilnujesz, żeby łączenie modułów odbywało się wcześnie.
- Na koniec organizujesz próbę generalną pokazu z całym zespołem.

---

## Osoba B — budynek

**W jednym zdaniu:** zamieniasz plan IV piętra ze zdjęcia w dokładny „cyfrowy opis budynku”, na którym działa cały system.

**Co dostarczasz:** obraz planu i plik `data/demo/building.json` z całym piętrem (pokoje, korytarze, drzwi, klatki schodowe, wyjścia, pojemności, czujki), a na koniec — jeśli starczy czasu — automatyczne odczytywanie planu ze zdjęcia.

**Od kogo zależą inni:** symulacja (C) i animacja (D) będą wyglądać realistycznie dopiero na Twoim pełnym piętrze. Do tego czasu pracują na małym fragmencie, który już jest w repozytorium.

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
- **Jak sprawdzić:** `uv run pytest` przechodzi (testy same wykryją np. drzwi do nieistniejącego pokoju albo brak wyjścia). Gdy D ma już rysowanie planu — obejrzyj swój budynek na ekranie i porównaj z obrazem.

### Krok B4 — „czytnik” budynku
- Agent tworzy w `floorplan/importer.py` prosty element, który wczytuje Twój plik i sprawdza go (nazwa ustalona: `JsonBuildingLoader`). Potem A podłącza go do programu.
  > Zaimplementuj JsonBuildingLoader w floorplan/importer.py i testy w tests/test_floorplan.py zgodnie z context.md. Najpierw plan.
- **Jak sprawdzić:** testy przechodzą; daj znać osobie A, że może podłączyć.

### Krok B5 (opcjonalny, na koniec) — automatyczny odczyt planu ze zdjęcia
- Tylko jeśli całość już działa i jest czas. Najpierw ustal z A, czy warto i jakie biblioteki dodać.
- **Jak sprawdzić:** odczytany automatycznie budynek przechodzi testy i wygląda na ekranie podobnie do ręcznego.

---

## Osoba C — symulacja pożaru i ewakuacji

**W jednym zdaniu:** budujesz „silnik”, który sekunda po sekundzie liczy, jak rozchodzi się ogień i dym, jak uciekają ludzie, którędy powinni iść i kto nie zdoła wyjść.

**Co dostarczasz:** element `Engine` w `simulation/`, który z budynku i scenariusza (gdzie pożar, ilu ludzi, czy były ćwiczenia) tworzy co krok nową „stopklatkę” sytuacji.

**Wzór, do którego zmierzasz:** `data/demo/snapshot_example.json` — tak ma wyglądać wynik Twojej symulacji po 2 minutach. Przeczytaj też `docs/expert-interview.md` (sekcje 5 i 7) — to Twoje wymagania.

### Krok C1 — szkielet: czas płynie, ludzie są na miejscach
- Symulacja startuje: rozmieszcza ludzi w pokojach (według pojemności albo scenariusza), a w każdym kroku przesuwa czas. Jeszcze bez ognia.
  > Zaimplementuj w simulation/engine.py szkielet klasy Engine (reset i step) zgodnie z context.md. Na razie bez ognia i ruchu ludzi. Najpierw plan.
- **Jak sprawdzić:** agent pokazuje prosty opis: „czas 0 s, 20 osób w pokojach (tyle wynika z pojemności pokoi w przykładowym fragmencie); czas 10 s, …”. Testy przechodzą.

### Krok C2 — ogień
- Ogień zaczyna się w pokoju ze scenariusza i z czasem przechodzi do sąsiednich pomieszczeń przez otwarte drzwi. Pokoje z dużą ilością materiałów palnych palą się szybciej. Tempo ustawiasz w `config.yaml` (sekcja `simulation`).
- **Jak sprawdzić:** po kilku minutach symulacji ogień obejmuje sensowne sąsiednie pomieszczenia, a nie „skacze” przez cały budynek.

### Krok C3 — dym i czujki
- Dym rozchodzi się szybciej niż ogień, głównie korytarzami. Gdy jest go dużo, przejście staje się **nieprzejezdne**. Czujki „włączają się”, gdy dotrze do nich dym (`simulation/detectors.py`).
- Wymaganie eksperta: jeśli pożar jest na drodze ewakuacyjnej, po **kilku minutach** przestaje się ona nadawać do ewakuacji.
- **Jak sprawdzić:** w opisie widać, które czujki się włączyły i w jakiej kolejności; korytarz przy pożarze staje się nieprzejezdny po kilku minutach.

### Krok C4 — trasy ewakuacji
- Dla każdego pomieszczenia program wyznacza najkrótszą **bezpieczną** drogę do wyjścia, omijając dym, ogień i zablokowane drzwi. Gdy sytuacja się zmienia, trasa też się zmienia. Jeśli bezpiecznej drogi nie ma — trasa jest oznaczona jako niebezpieczna.
- **Jak sprawdzić:** dla pokoju przy zablokowanym wyjściu trasa prowadzi do innej klatki; gdy dym odetnie korytarz, trasy się zmieniają.

### Krok C5 — ludzie
- Ludzie najpierw **zwlekają** (bez ćwiczeń kilka minut — czekają na potwierdzenie zagrożenia), potem idą swoją trasą. Osoby o ograniczonej mobilności idą wolniej. W wąskich miejscach tworzą się zatory. Kto nie ma bezpiecznej drogi — jest **uwięziony**; kto długo przebywa w ogniu lub gęstym dymie — **nieprzytomny**.
- **Jak sprawdzić:** w scenariuszu z ćwiczeniami ludzie wychodzą szybciej niż bez nich; osoba wolniejsza wychodzi później; ktoś odcięty przez dym jest oznaczony jako uwięziony.

### Krok C6 — dostrojenie i oddanie
- Uruchom scenariusz demo i sprawdź z zespołem, czy przebieg wygląda wiarygodnie w świetle wywiadu z ekspertem. Popraw liczby w `config.yaml`.
- Powiedz osobie A, że `Engine` jest gotowy do podłączenia.
- **Jak sprawdzić:** po podłączeniu animacja (D) pokazuje Twoją symulację „na żywo”.

**Pamiętaj:** to uproszczony model. Ma być wiarygodny na pokazie, ale nie jest prawdziwym narzędziem do oceny zagrożenia.

---

## Osoba D — to, co widać i słychać (oraz pokaz)

**W jednym zdaniu:** budujesz ekran, na którym na tle planu piętra widać rozchodzący się ogień, dym, ludzi i drogi ewakuacji, a obok panel dowódcy z meldunkami i rozmową głosową — i przygotowujesz pokaz dla sędziów.

**Co dostarczasz:** stronę otwieraną w Chrome (`web/`), która na bieżąco pokazuje sytuację, oraz scenariusz pokazu.

**Na czym możesz pracować od razu:** na przykładowym budynku i stopklatce — nie musisz czekać na symulację.

### Krok D1 — projekt ekranu (bez komputera)
- Narysuj na kartce: gdzie plan, gdzie panel dowódcy, jakie liczby na górze (np. „w budynku: 7, uwięzieni: 1”), gdzie meldunek, gdzie czat i przycisk mikrofonu. Ustal kolory: ogień, dym, ludzie według stanu, trasy bezpieczne/niebezpieczne.
- **Jak sprawdzić:** zespół akceptuje szkic.

### Krok D2 — strona startuje i dostaje dane
- Agent przygotowuje serwer strony (`web/server.py`, nazwa ustalona: `create_app`), który wysyła do przeglądarki opis budynku i kolejne stopklatki. Potem poproś osobę A o podłączenie — od tej chwili zobaczysz stronę w przeglądarce.
  > Zaimplementuj create_app w web/server.py zgodnie z context.md (sekcja 7, zasada 4): strona, WebSocket z budynkiem i snapshotami. Najpierw plan.
- **Jak sprawdzić:** po uruchomieniu programu otwierasz `http://127.0.0.1:8000` w Chrome i widzisz stronę (na razie może być pusta) — agent pokazuje, że dane dochodzą.

### Krok D3 — rysowanie planu
- Na stronie rysują się pomieszczenia (obrysy z nazwami), drzwi i wyjścia; później w tle obraz planu od B.
- **Jak sprawdzić:** układ na ekranie wygląda jak fragment planu przy klatce K2.

### Krok D4 — ogień, dym, ludzie, trasy
- Kolor pomieszczeń według ognia (czerwień) i dymu (szarość). Ludzie jako kropki w kolorze stanu (np. zielona — ewakuuje się, czerwona — uwięziona). Trasy jako strzałki (zielone — bezpieczne, czerwone — niebezpieczne). Włączone czujki wyróżnione.
- Zmiany mają być **płynne** (animacja), a nie skokowe.
- **Jak sprawdzić:** na przykładowej stopklatce od razu widać: gdzie się pali, gdzie jest dym, kto jest uwięziony i które wyjście jest zablokowane.

### Krok D5 — panel dowódcy
- Liczby na górze, meldunek (najważniejsze fakty + krótki tekst), lista uwięzionych z pomieszczeniami.
- **Jak sprawdzić:** dowódca w 5 sekund wie: ilu ludzi, gdzie, co się pali, które wyjścia zablokowane.

### Krok D6 — czat tekstowy
- Pole do wpisania pytania i lista odpowiedzi. Pytanie trafia do agenta (A), odpowiedź wraca na ekran.
- **Jak sprawdzić:** po podłączeniu agenta przez A pytanie „Ilu ludzi jest w budynku?” dostaje sensowną odpowiedź.

### Krok D7 — głos
- Przycisk mikrofonu: mówisz pytanie, przeglądarka zamienia je na tekst. Nowe meldunki i odpowiedzi są czytane na głos po polsku.
- Działa najlepiej w Chrome i wymaga internetu — czat tekstowy zawsze zostaje jako zapas.
- **Jak sprawdzić:** zadajesz pytanie głosem i słyszysz odpowiedź.

### Krok D8 — pokaz dla sędziów
- Scenariusz pokazu (3–5 minut): problem → plan budynku → wybuch pożaru → rozchodzenie się dymu → meldunek dla dowódcy → pytanie głosowe → wnioski z wywiadu z ekspertem. Uprzedź, że symulacja jest uproszczona.
- **Jak sprawdzić:** próba generalna z całym zespołem, z mierzeniem czasu.

---

## Jak to się łączy w czasie

| Etap | A | B | C | D |
|---|---|---|---|---|
| Start | krok 0, A1 | krok 0, B1, B2 | krok 0, przeczytaj wywiad | krok 0, D1 |
| Praca równoległa | A2, A3 | B3, B4 | C1–C3 | D2–D4 |
| Pierwsze łączenie | podłącza D, potem B i C | sprawdza budynek na ekranie D | C4, C5 | D5, D6 |
| Całość | podłącza agenta | B5 (opcjonalnie) | C6 | D7 |
| Finał | próba generalna | pomoc w pokazie | pomoc w pokazie | D8 |

**Kto na kogo czeka:**
- **Nikt nie czeka na start** — każdy ma przykładowe dane.
- **D** potrzebuje, żeby **A** podłączył stronę do programu (krok D2), żeby zobaczyć ją w przeglądarce — zróbcie to jak najwcześniej.
- **Pełny pokaz** wymaga budynku od **B** i symulacji od **C**; meldunki i czat — agenta od **A**.
