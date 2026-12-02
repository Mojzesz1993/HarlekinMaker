# HarlekinMaker — Ustrukturyzowane Studio Powieści AI (250–600 stron maszynopisu)

Lokalna aplikacja webowa do pisania pełnowymiarowych, spójnych powieści (**250–600 znormalizowanych stron maszynopisu**, gdzie **1 strona = 1 800 znaków ze spacjami**) w oparciu o **Google Gemini API**.

## Najważniejsze możliwości

1. **Bogata konfiguracja parametrów początkowych (Etap 0)**:
   - Gotowe presety gatunkowe (*Romans współczesny / Harlekin*, *Romans historyczny*, *Dark Romance*, *Przygodowo-romantyczna*, *Romantasy*, *Thriller*, *Powieść obyczajowa*, *Sci-Fi*),
   - Suwaki `0–10`: *Romantyczność*, *Pikantność (Spice)*, *Przygodowość i akcja*, *Tajemnica i intryga*, *Mroczność*, *Humor*, *Tempo fabuły*, *Balans: Opisy vs Dialogi* + **własne suwaki użytkownika**,
   - Perspektywa narracji (*1. osoba*, *3. osoba bliska*, *Dual POV — naprzemienna perspektywa dwojga bohaterów*, *wszechwiedząca*), czas narracji, klimat, styl, typ zakończenia (*HEA*, *HFN*, *słodko-gorzkie*, *twist*), motywy (*tropes*),
   - Wybór **języka docelowego powieści** (z opcjonalnym przełącznikiem *„Konspekt roboczy po polsku”* dla języków obcych).
2. **Etap 1 — Spis Treści + Biblia Powieści**:
   - Propozycja tytułu, podtytułu, *logline*, pełnej **Biblii Powieści** (karty postaci, relacje, lokacje, wytyczne stylu) oraz **Spisu Treści** z budżetem stron,
   - Ręczna edycja wszystkich pól + funkcja **„Wdróż uwagi przez AI”** (globalnie lub dla wybranego rozdziału).
3. **Etap 2 — Szczegółowy Konspekt Scen**:
   - Podział każdego rozdziału na 3–6 konkretnych scen (POV, miejsce i czas, postacie, przebieg akcji, konflikt, cel emocjonalny, limit stron),
   - Ręczna edycja oraz przebudowa konspektu przez AI z uwagami autora.
4. **Etap 3 — Autopilot Pisania Prozy, Pamięć Krocząca i Kontrola Jakości**:
   - Kolejka **Autopilot** działająca w tle z podglądem na żywo, przyciskiem **Pauza / Wznów** i zapisem stanu po każdej scenie w lokalnej bazie SQLite,
   - **Pamięć krocząca** aktualizowana po każdej scenie (kronika fabuły + aktualny stan bohaterów + końcówka poprzedniej sceny),
   - **Pilnowanie budżetu stron (Auto-Expand)** pogłębiające zbyt krótkie sceny oraz zestaw **reguł anty-kliszowych AI**,
   - Ręczna edycja, przepisywanie pojedynczej sceny z uwagami oraz przycisk **„Szlif redaktorski rozdziału”**.
5. **Eksport i Kopia Zapasowa**:
   - **DOCX** (sformatowany maszynopis wydawniczy), **EPUB** (e-book na czytniki), **PDF** (format książkowy A5 z obsługą znaków Unicode), **Markdown**, **TXT** oraz kopia zapasowa projektu **JSON** (z możliwością ponownego importu).

---

## Szybkie uruchomienie (Windows)

1. Kliknij dwukrotnie plik **`start.bat`** (lub uruchom go z terminala).
2. Przeglądarka otworzy aplikację pod adresem **`http://127.0.0.1:8666`**.
3. W prawym górnym rogu kliknij **„Ustaw klucz Gemini API”**, wklej swój klucz z Google AI Studio i wybierz modele dla poszczególnych ról (lub wpisz `GEMINI_API_KEY=...` w pliku `.env`).

### Tryb deweloperski (opcjonalnie)
Uruchom **`start-dev.bat`**, aby wystartować backend z auto-przeładowaniem (`:8666`) oraz serwer deweloperski Vite (`http://localhost:5173`).
