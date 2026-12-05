# Wywiad z ekspertem – straż pożarna

Odpowiedzi eksperta na pytania zespołu. Poprawiono pisownię i ujednolicono język; treść odpowiedzi bez zmian.

## 1. Potrzeby informacyjne podczas akcji

**1.1. Jakie informacje są dla dowódcy najważniejsze w pierwszych minutach akcji w budynku i w jakiej kolejności?**
Czy w budynku znajdują się ludzie, ilu ich jest, czy w budynku znajdują się substancje niebezpieczne, na które trzeba zwrócić uwagę.

**1.2. Jakich informacji obecnie najczęściej brakuje albo docierają one z opóźnieniem lub są niewiarygodne?**
Jak duży jest już pożar, ile pomieszczeń objął, czy jest to jedno miejsce pożaru, czy drogi ewakuacyjne są drożne, czy wyjścia ewakuacyjne nie są zablokowane, ile rot wystarczy do wstępnego rozeznania.

**1.3. Jakim kanałem informacje z systemu powinny trafiać do straży? Jaka forma i objętość komunikatu są akceptowalne w trakcie działań?**
Łącznością radiową: od strażaków do dowódcy, od dowódcy do stanowiska kierowania, a równolegle stanowisko kierowania powinno słyszeć to, co mówi rota. Komunikacja werbalna. Automatyczne informowanie o zużyciu powietrza w aparatach oddechowych.

## 2. Wykrywanie osób w budynku objętym pożarem

**2.1. Czy spotkał się Pan z zastosowaniem radarów mmWave lub innych technologii radiowych do wykrywania obecności ludzi w pomieszczeniach?**
Nie.

**2.2. Czy w warunkach pożaru rozwiązanie wykrywające obecność, ruch lub oddech człowieka miałoby realną wartość operacyjną?**
Tak.

**2.3. Jaki poziom pewności takiej informacji byłby wystarczający, aby wpłynąć na kolejność przeszukiwania pomieszczeń?**
Jeżeli byłby sygnał, trzeba by go sprawdzić – pod warunkiem, że to przetestowany, wiarygodny system.

## 3. Dane z instalacji budynkowych

**3.1. Jakie informacje można dziś pozyskać z instalacji w budynkach zgodnych z przepisami (SSP, oddymianie, kontrola dostępu)?**
Lokalizację pożaru, obecność dymu, kierunek rozprzestrzeniania się dymu.

**3.2. Jak ocenia Pan niezawodność tych systemów w trakcie rozwoju pożaru?**
Wszystkie dane są wiarygodne, bo są to systemy certyfikowane.

## 4. Architektura rozwiązania

**4.1. Czy system powinien działać lokalnie w budynku, czy może korzystać z serwera zewnętrznego?**
Może korzystać z serwera zewnętrznego.

## 5. Dynamika pożaru w obiektach noclegowych

**5.1. Jak przebiega rozwój pożaru i rozprzestrzenianie się dymu w obiektach typu hotel lub dom studencki?**
Pożar rozwija się szybko ze względu na duże nagromadzenie materiałów palnych.

**5.2. Po jakim czasie drogi ewakuacyjne przestają nadawać się do bezpiecznej ewakuacji?**
Jeżeli pożar jest na drodze ewakuacyjnej, po kilku minutach droga przestaje się nadawać do ewakuacji.

**5.3. Jakie czynniki najbardziej przyspieszają lub spowalniają rozwój zagrożenia?**
Dopływ powietrza, nagromadzenie materiałów palnych, brak skutecznych urządzeń oddymiających.

## 6. Ocena narzędzia

**6.1. Co sprawdziłby Pan w pierwszej kolejności, zanim mógłby Pan zarekomendować takie narzędzie?**
Sprawdziłbym w praktyce, czy w zadymionym pomieszczeniu, przy braku widoczności, system jest w stanie wykryć obecność człowieka – w szczególności człowieka bez oznak życiowych.

**6.2. Jakie ryzyka związane z jego stosowaniem uważa Pan za najpoważniejsze?**
Błędne wskazywanie lokalizacji ludzi, co dezorganizowałoby pracę strażaków.

## 7. Zachowanie ludzi podczas ewakuacji

Pytań z tej części nie było na liście przekazanej do dokumentu; tematy odtworzone z odpowiedzi.

**7.1. Jak szybko ludzie rozpoczynają ewakuację?**
Jeżeli wcześniej przeprowadzano ćwiczenia ewakuacyjne, ludzie ewakuują się bezzwłocznie; w przeciwnym razie zajmuje im to kilka minut.

**7.2. Co najbardziej utrudnia ewakuację?**
Zatory na pionowych i poziomych drogach ewakuacyjnych, niedrożność wyjść ewakuacyjnych, brak znajomości budynku, osoby niepełnosprawne.

**7.3. Jak ludzie reagują na alarm?**
Raczej czekają na potwierdzenie zagrożenia i nie uciekają od razu.

## Wnioski dla projektu

| Wniosek | Gdzie w projekcie |
|---|---|
| Meldunek dla dowódcy w kolejności: ludzie, substancje niebezpieczne, rozmiar pożaru, drożność dróg i wyjść, liczba rot (1.1, 1.2) | `agent/situation.py` – fakty liczone w kodzie, LLM je tylko formułuje |
| Komunikacja głosowa (1.3) | `web/static/voice.js` |
| Dane z SSP: lokalizacja pożaru, dym, kierunek dymu – wiarygodne (3.1, 3.2) | `simulation/detectors.py` |
| Serwer zewnętrzny jest dopuszczalny (4.1) | Claude przez Anthropic API – `agent/llm.py` |
| Szybki rozwój pożaru; droga ewakuacyjna nieużyteczna po kilku minutach (5.1–5.3) | `simulation/hazards.py`, parametry w `config.yaml` |
| Substancje niebezpieczne i materiały palne w pomieszczeniach (1.1, 5.3) | `contracts/models.py`, `data/demo/building.json` |
| Opóźnienie reakcji, zatory, zablokowane wyjścia, osoby niepełnosprawne (7.1–7.3) | `simulation/crowd.py`, parametry w `config.yaml` |
| Informacja o ludziach musi mieć źródło i pewność; błędna lokalizacja to największe ryzyko (2.3, 6.1, 6.2) | `contracts/models.py` |
| Poza obecnym zakresem: mmWave, łączność radiowa, zużycie powietrza w aparatach | rozszerzenia na później |
