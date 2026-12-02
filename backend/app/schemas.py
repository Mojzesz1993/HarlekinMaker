"""Modele Pydantic dla API oraz Structured Outputs Gemini API."""

from typing import List, Optional
from pydantic import BaseModel, Field


class CustomSlider(BaseModel):
    name: str
    value: int = Field(ge=0, le=10)


class StoryParameters(BaseModel):
    genre: str = "Romans współczesny"
    romance: int = Field(default=8, ge=0, le=10)
    spice: int = Field(default=5, ge=0, le=10)
    adventure: int = Field(default=5, ge=0, le=10)
    mystery: int = Field(default=5, ge=0, le=10)
    darkness: int = Field(default=3, ge=0, le=10)
    humor: int = Field(default=5, ge=0, le=10)
    pacing: int = Field(default=5, ge=0, le=10)
    dialogue_ratio: int = Field(default=6, ge=0, le=10)
    climate: str = "Zmysłowy, emocjonalny, pełen napięcia"
    pov: str = "dual_pov_1st"
    tense: str = "past"
    style: str = "Płynny, emocjonalny, bogaty w dialogi i obserwacje zmysłowe"
    ending_type: str = "hea"
    tropes: List[str] = Field(default_factory=list)
    custom_sliders: List[CustomSlider] = Field(default_factory=list)
    additional_notes: str = ""


class CharacterCard(BaseModel):
    name: str
    role: str = Field(description="Rola w powieści, np. Główna bohaterka, Główny bohater, Antagonista, Drugoplanowa")
    age: str = Field(description="Wiek postaci")
    appearance: str = Field(description="Szczegółowy wygląd zewnętrzny, cechy charakterystyczne, styl ubioru")
    personality: str = Field(description="Charakter, zalety, wady, temperament")
    backstory_and_secret: str = Field(description="Przeszłość postaci oraz skrywany sekret lub rana emocjonalna")
    motivation_and_goal: str = Field(description="Czego postać pragnie zewnętrznie, a czego naprawdę potrzebuje wewnętrznie")
    arc: str = Field(description="Łuk przemiany bohatera od rozdziału pierwszego do finału")
    speech_style: str = Field(description="Sposób mówienia, słownictwo, manieryzmy w dialogach")


class RelationshipItem(BaseModel):
    characters: str = Field(description="Para lub grupa postaci, np. 'Julia i Marek'")
    dynamic: str = Field(description="Charakter relacji na starcie i główne źródło napięcia")
    evolution: str = Field(description="Jak relacja ewoluuje w kolejnych częściach książki")


class LocationItem(BaseModel):
    name: str
    atmosphere_and_details: str = Field(description="Wygląd, detale zmysłowe, klimat miejsca")
    significance: str = Field(description="Znaczenie miejsca dla fabuły")


class StoryBible(BaseModel):
    main_conflict_and_arc: str = ""
    world_and_rules: str = ""
    style_guide: str = ""
    characters: List[CharacterCard] = Field(default_factory=list)
    relationships: List[RelationshipItem] = Field(default_factory=list)
    locations: List[LocationItem] = Field(default_factory=list)


# --- Schematy wyjściowe dla Gemini Structured Outputs ---

class GeneratedChapterTocItem(BaseModel):
    chapter_number: int
    title: str
    summary: str = Field(description="Zarys wydarzeń w rozdziale (3-5 konkretnych zdań)")
    turning_point: str = Field(description="Kluczowa zmiana emocjonalna lub fabularna pod koniec rozdziału")
    target_pages: float = Field(description="Planowana liczba znormalizowanych stron maszynopisu dla tego rozdziału")


class TocAndBibleGenerationOutput(BaseModel):
    title: str
    subtitle: str
    logline: str
    story_bible: StoryBible
    chapters: List[GeneratedChapterTocItem]


class GeneratedSceneOutlineItem(BaseModel):
    scene_number: int
    title: str
    pov_character: str = Field(description="Imię postaci, z której perspektywy (POV) pisana jest ta scena")
    setting_and_time: str = Field(description="Konkretne miejsce akcji, pora dnia, pogoda/otoczenie")
    characters_present: str = Field(description="Lista postaci występujących w tej scenie")
    synopsis: str = Field(description="Szczegółowy, krok po kroku przebieg wydarzeń w scenie (min. 4-6 zdań)")
    conflict_and_stakes: str = Field(description="Oś napięcia, sprzeczne cele rozmówców lub przeszkoda w tej scenie")
    emotional_beat_and_hook: str = Field(description="Zmiana emocjonalna i konkretny moment kończący scenę (bez wybiegania dalej)")
    target_pages: float = Field(description="Docelowa liczba stron maszynopisu sceny (zwykle 2.8 - 5.0)")


class GeneratedChapterScenesBlock(BaseModel):
    chapter_number: int
    scenes: List[GeneratedSceneOutlineItem]


class BatchOutlineGenerationOutput(BaseModel):
    chapters_scenes: List[GeneratedChapterScenesBlock]


class RollingMemoryState(BaseModel):
    story_so_far_chronicle: List[str] = Field(
        default_factory=list,
        description="Lista zwięzłych streszczeń zakończonych rozdziałów i kluczowych faktów",
    )
    active_character_states: str = Field(
        default="",
        description="Aktualny stan bohaterów: gdzie są, co wiedzą, stan relacji, odniesione rany, posiadane przedmioty",
    )
    unresolved_threads: str = Field(
        default="",
        description="Otwarte wątki, obietnice fabularne i tajemnice czekające na rozwiązanie",
    )
    recent_events_detail: str = Field(
        default="",
        description="Szczegółowe podsumowanie ostatnich 2-3 scen (fakty, dokładna pora dnia, ubiór, ustalenia w rozmowie)",
    )


class MemoryUpdateOutput(BaseModel):
    recent_scene_summary: str = Field(description="2-3 zdania konkretnych faktów z właśnie napisanej sceny")
    updated_character_states: str = Field(description="Zaktualizowany aktualny stan bohaterów, ich wiedzy, relacji i lokalizacji")
    updated_unresolved_threads: str = Field(description="Zaktualizowana lista otwartych wątków i napięć")


# --- Schematy żądań REST API ---

class CreateProjectRequest(BaseModel):
    title: str = ""
    topic: str
    target_language: str = "Polski"
    outline_in_polish: bool = False
    target_pages: int = Field(default=320, ge=250, le=600)
    parameters: StoryParameters


class UpdateProjectConfigRequest(BaseModel):
    title: Optional[str] = None
    subtitle: Optional[str] = None
    logline: Optional[str] = None
    topic: Optional[str] = None
    target_language: Optional[str] = None
    outline_in_polish: Optional[bool] = None
    target_pages: Optional[int] = Field(default=None, ge=250, le=600)
    parameters: Optional[StoryParameters] = None
    story_bible: Optional[StoryBible] = None


class ChapterUpsertItem(BaseModel):
    id: Optional[str] = None
    chapter_number: int
    title: str
    summary: str
    turning_point: str = ""
    target_pages: float = 12.0


class SaveChaptersRequest(BaseModel):
    chapters: List[ChapterUpsertItem]


class SceneUpsertItem(BaseModel):
    id: Optional[str] = None
    scene_number: int
    title: str
    pov_character: str
    setting_and_time: str
    characters_present: str
    synopsis: str
    conflict_and_stakes: str
    emotional_beat_and_hook: str
    target_pages: float = 3.5


class SaveChapterScenesRequest(BaseModel):
    scenes: List[SceneUpsertItem]


class AIRevisionRequest(BaseModel):
    instructions: str
    chapter_id: Optional[str] = None
    scene_id: Optional[str] = None


class UpdateSceneContentRequest(BaseModel):
    content: str


class UpdateSettingsRequest(BaseModel):
    api_key: Optional[str] = None
    planning_model: Optional[str] = None
    prose_model: Optional[str] = None
    memory_model: Optional[str] = None
