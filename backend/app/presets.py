"""Presety gatunkowe, stałe wydawnicze oraz reguły anty-kliszowe dla HarlekinMaker."""

CHARS_PER_MANUSCRIPT_PAGE = 1800  # 1 znormalizowana strona maszynopisu = 1800 znaków ze spacjami

SUPPORTED_LANGUAGES = [
    {"code": "pl", "label": "Polski", "native_name": "polski"},
    {"code": "en", "label": "Angielski (English)", "native_name": "English"},
    {"code": "de", "label": "Niemiecki (Deutsch)", "native_name": "Deutsch"},
    {"code": "es", "label": "Hiszpański (Español)", "native_name": "Español"},
    {"code": "fr", "label": "Francuski (Français)", "native_name": "Français"},
    {"code": "it", "label": "Włoski (Italiano)", "native_name": "Italiano"},
    {"code": "uk", "label": "Ukraiński (Українська)", "native_name": "українська"},
    {"code": "pt", "label": "Portugalski (Português)", "native_name": "Português"},
    {"code": "cs", "label": "Czeski (Čeština)", "native_name": "čeština"},
]

POV_OPTIONS = [
    {
        "id": "dual_pov_1st",
        "label": "Dual POV — 1. osoba naprzemiennie (dwoje głównych bohaterów)",
        "prompt_desc": "Narracja pierwszoosobowa ('ja') prowadzona naprzemiennie z perspektywy dwojga głównych bohaterów (zawsze zgodnie z polem POV danej sceny).",
    },
    {
        "id": "1st_person",
        "label": "1. osoba liczby pojedynczej ('ja' — jeden główny narrator)",
        "prompt_desc": "Ścisła narracja pierwszoosobowa ('ja') z perspektywy głównego bohatera/bohaterki; czytelnik wie i widzi tylko to, co postać POV.",
    },
    {
        "id": "3rd_person_limited",
        "label": "3. osoba bliska bohaterowi (personalna / zza ramienia)",
        "prompt_desc": "Narracja trzecioosobowa personalna (bliska postać POV danej sceny — dostęp wyłącznie do myśli i zmysłów tej jednej postaci w obrębie sceny, bez skakania po głowach).",
    },
    {
        "id": "dual_pov_3rd",
        "label": "Dual POV — 3. osoba bliska naprzemiennie",
        "prompt_desc": "Narracja trzecioosobowa bliska, przełączana pomiędzy dwojgiem głównych bohaterów w zależności od wyznaczonego POV sceny.",
    },
    {
        "id": "3rd_person_omniscient",
        "label": "3. osoba wszechwiedząca (klasyczna epicka)",
        "prompt_desc": "Narracja trzecioosobowa z epickim, wszechwiedzącym narratorem zdolnym obserwować szersze tło i emocje wielu postaci.",
    },
]

TENSE_OPTIONS = [
    {"id": "past", "label": "Czas przeszły (klasyczny powieściowy)", "prompt_desc": "Czas przeszły literacki."},
    {"id": "present", "label": "Czas teraźniejszy (dynamiczny, współczesny)", "prompt_desc": "Czas teraźniejszy narracji."},
]

ENDING_OPTIONS = [
    {"id": "hea", "label": "Happy End / HEA (pełne spełnienie bohaterów)"},
    {"id": "hfn", "label": "Happy For Now (optymistyczne, realistyczne domknięcie)"},
    {"id": "bittersweet", "label": "Słodko-gorzkie (zwycięstwo okupione kosztem)"},
    {"id": "twist", "label": "Zaskakujący zwrot akcji w finale"},
    {"id": "open", "label": "Otwarte / refleksyjne"},
    {"id": "tragic", "label": "Dramatyczne / tragiczne"},
]

GENRE_PRESETS = [
    {
        "id": "harlekin_contemporary",
        "name": "Romans współczesny / Harlekin",
        "description": "Silna chemia między bohaterami, emocjonalne dylematy, wyraziste dialogi i satysfakcjonujący Happy End.",
        "parameters": {
            "genre": "Romans współczesny",
            "romance": 10,
            "spice": 6,
            "adventure": 4,
            "mystery": 4,
            "darkness": 3,
            "humor": 5,
            "pacing": 5,
            "dialogue_ratio": 6,
            "climate": "Zmysłowy, emocjonalny, pełen napięcia między bohaterami i malowniczych detali codzienności",
            "pov": "dual_pov_1st",
            "tense": "past",
            "style": "Płynny, emocjonalny, bogaty w podteksty w dialogach i zmysłowe obserwacje",
            "ending_type": "hea",
            "tropes": ["Silne przyciąganie", "Tajemnica z przeszłości", "Wymuszona bliskość"],
        },
    },
    {
        "id": "historical_romance",
        "name": "Romans historyczny / Kostiumowy",
        "description": "Konwenanse epoki, bale, pojedynki, zakazane uczucie i bogate tło obyczajowe.",
        "parameters": {
            "genre": "Romans historyczny",
            "romance": 9,
            "spice": 5,
            "adventure": 6,
            "mystery": 5,
            "darkness": 4,
            "humor": 4,
            "pacing": 4,
            "dialogue_ratio": 5,
            "climate": "Elegancki, nastrojowy, z wyczuciem realiów historycznych, etykiety i ukrytych namiętności",
            "pov": "dual_pov_3rd",
            "tense": "past",
            "style": "Elegancka, plastyczna proza z subtelną stylizacją językową bez archaicznej przesady",
            "ending_type": "hea",
            "tropes": ["Mezalians", "Skandal towarzyski", "Małżeństwo z rozsądku"],
        },
    },
    {
        "id": "dark_romance",
        "name": "Dark Romance / Romans z niebezpieczeństwem",
        "description": "Mroczny klimat, moralnie niejednoznaczni bohaterowie, wysokie stawki i intensywna namiętność.",
        "parameters": {
            "genre": "Dark Romance / Sensacyjny romans",
            "romance": 9,
            "spice": 8,
            "adventure": 7,
            "mystery": 7,
            "darkness": 8,
            "humor": 2,
            "pacing": 6,
            "dialogue_ratio": 6,
            "climate": "Duszny, niebezpieczny, nocny, pełen adrenaliny i magnetycznego napięcia",
            "pov": "dual_pov_1st",
            "tense": "past",
            "style": "Intensywny, ostry, naładowany emocjami i ostrymi wymianami zdań",
            "ending_type": "hea",
            "tropes": ["Enemies to lovers", "Moralnie szary bohater", "Ochrona w świecie zagrożeń"],
        },
    },
    {
        "id": "adventure_romance",
        "name": "Przygodowo-romantyczna (Wyprawa i skarb)",
        "description": "Egzotyczne podróże, zagadki, pościgi i rodzące się w ogniu przygody uczucie.",
        "parameters": {
            "genre": "Powieść przygodowo-romantyczna",
            "romance": 7,
            "spice": 4,
            "adventure": 9,
            "mystery": 8,
            "darkness": 4,
            "humor": 6,
            "pacing": 7,
            "dialogue_ratio": 6,
            "climate": "Słoneczny i egzotyczny, pełen ruchu, odkryć, zagadek i przekomarzań bohaterów",
            "pov": "dual_pov_3rd",
            "tense": "past",
            "style": "Żywy, filmowy, pełen barwnych krajobrazów i błyskotliwego przekomarzania się",
            "ending_type": "hea",
            "tropes": ["Wspólna wyprawa", "Rywale zmuszeni do współpracy", "Zaginiony sekret"],
        },
    },
    {
        "id": "romantasy",
        "name": "Romantasy (Fantasy + Romans)",
        "description": "Magiczny świat, dworskie intrygi, pradawne moce i powoli budowane zakazane uczucie.",
        "parameters": {
            "genre": "Romantasy",
            "romance": 8,
            "spice": 6,
            "adventure": 8,
            "mystery": 7,
            "darkness": 6,
            "humor": 4,
            "pacing": 5,
            "dialogue_ratio": 5,
            "climate": "Baśniowo-mroczny, pełen dworskich intryg, magii i zmysłowego napięcia slow-burn",
            "pov": "1st_person",
            "tense": "past",
            "style": "Plastyczny, sugestywny, łączący budowanie świata z silną perspektywą wewnętrzną",
            "ending_type": "hea",
            "tropes": ["Slow-burn", "Dworskie intrygi", "Ukryta moc"],
        },
    },
    {
        "id": "thriller_mystery",
        "name": "Thriller / Kryminał psychologiczny",
        "description": "Gęsta intryga, fałszywe tropy, mroczne sekrety i narastająca paranoja aż do finału.",
        "parameters": {
            "genre": "Thriller / Kryminał",
            "romance": 3,
            "spice": 2,
            "adventure": 6,
            "mystery": 10,
            "darkness": 8,
            "humor": 2,
            "pacing": 7,
            "dialogue_ratio": 5,
            "climate": "Surowy, niepokojący, mglisty, z poczuciem tykającego zegara",
            "pov": "3rd_person_limited",
            "tense": "past",
            "style": "Precyzyjny, sugestywny, oszczędny w ozdobnikach, budujący suspens detalami",
            "ending_type": "twist",
            "tropes": ["Niewiarygodny świadek", "Zbrodnia sprzed lat", "Zamknięty krąg podejrzanych"],
        },
    },
    {
        "id": "family_drama",
        "name": "Powieść obyczajowa / Saga życiowa",
        "description": "Głęboka psychologia postaci, więzi rodzinne, tajemnice pokoleniowe i przemiana życiowa.",
        "parameters": {
            "genre": "Powieść obyczajowa",
            "romance": 6,
            "spice": 3,
            "adventure": 3,
            "mystery": 6,
            "darkness": 4,
            "humor": 5,
            "pacing": 4,
            "dialogue_ratio": 5,
            "climate": "Ciepły, nostalgiczny, refleksyjny, mocno osadzony w lokalnym krajobrazie",
            "pov": "3rd_person_limited",
            "tense": "past",
            "style": "Dojrzała, literacka polszczyzna bogata w obserwacje psychologiczne i detale obyczajowe",
            "ending_type": "bittersweet",
            "tropes": ["Powrót w rodzinne strony", "List lub dziennik sprzed lat", "Druga szansa"],
        },
    },
    {
        "id": "scifi_adventure",
        "name": "Science Fiction / Space Opera",
        "description": "Odległe światy, technologia przyszłości, dylematy ludzkości i wielka przygoda.",
        "parameters": {
            "genre": "Science Fiction",
            "romance": 4,
            "spice": 2,
            "adventure": 9,
            "mystery": 8,
            "darkness": 6,
            "humor": 4,
            "pacing": 6,
            "dialogue_ratio": 5,
            "climate": "Kosmiczny, chłodno-industrialny przeplatany poczuciem odkrywania nieznanego",
            "pov": "3rd_person_limited",
            "tense": "past",
            "style": "Klarowny, obrazowy, łączący wiarygodny detal techniczny z ludzkimi emocjami",
            "ending_type": "hfn",
            "tropes": ["Anomalia w przestrzeni", "Załoga wyrzutków", "Pierwszy kontakt"],
        },
    },
]

ANTI_CLICHE_RULES = """
ZASADY RZEMIOSŁA LITERACKIEGO I ZAKAZ KLISZ AI (BEZWZGLĘDNIE PRZESTRZEGAJ):
1. "Show, don't tell" (Obrazuj zamiast referować): Zamiast pisać "była zdenerwowana" albo "poczuł gniew", pokaż konkretny gest, zawahanie w głosie, zachowanie w przestrzeni lub fizyczny detal otoczenia.
2. ZAKAZ wytartych kalek LLM (w dowolnym języku, szczególnie polskim i angielskim):
   - Nie używaj fraz typu: "wypuściła powietrze, którego nie wiedziała, że wstrzymuje" / "released a breath she didn't know she was holding",
   - Nie nadużywaj: "dreszcz przebiegł jej/mu po plecach", "jego oczy pociemniały z pożądania/gniewu", "serce zabiło jak oszalałe", "czas jakby się zatrzymał", "w powietrzu można było kroić napięcie nożem", "symfonia zmysłów", "testament to", "gobelin losu", "kalejdoskop emocji",
   - Unikaj kończenia każdej sceny moralizatorskim podsumowaniem lub patetycznym jednozdaniowym aforyzmem ("Wiedziała już, że nic nigdy nie będzie takie samo"). Kończ sceny konkretnym obrazem, kwestią dialogową, decyzją lub zawieszonym napięciem!
3. Naturalne dialogi:
   - Ludzie rzadko mówią pełnymi, podręcznikowymi zdaniami i NIE zwracają się do siebie po imieniu w co drugiej wypowiedzi.
   - Używaj podtekstów, przemilczeń, przerywania sobie, indywidualnych tików językowych zgodnych z Kartą Postaci.
   - W języku polskim stosuj prawidłowy zapis dialogów z półpauzą (– Kwestia dialogowa – wtrącenie narratora. – Dalsza część.). W innych językach stosuj natywną interpunkcję wydawniczą danego języka (np. cudzysłowy dla angielskiego, niemieckiego itd.).
4. Kontrola tempa:
   - Nigdy nie wybiegaj w przyszłość poza zakres bieżącej sceny! Nie streszczaj wydarzeń zaplanowanych na kolejne sceny ani rozdziały.
   - Rozwijaj scenę w czasie rzeczywistym (scene-by-scene, nie summary): daj wybrzmieć otoczeniu, zmysłom (zapach, dźwięk, faktura, światło), mikroreakcjom i pełnej wymianie argumentów.
""".strip()
