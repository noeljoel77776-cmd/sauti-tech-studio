"""Content languages: writer instructions + local voice model (Meta MMS-TTS) per language. Latin-script only
(the slide renderer doesn't shape right-to-left / Indic scripts)."""
LANGS = {
    "sw": {"name": "Kiswahili (Tanzania)", "voice": "swh",
           "style": "Natural everyday Tanzanian Swahili (Bongo) the way young people in Dar talk - friendly, a bit of street flavour "
                    "('Mambo vipi!', 'Sikia hii', 'Kiufupi', 'Usipitwe'), not stiff textbook Swahili. Keep common English tech words."},
    "sheng": {"name": "Sheng / Swahili-English mix (Kenya)", "voice": "swh",
              "style": "Nairobi Sheng and Swahili-English code-switching the way Gen-Z Kenyans talk ('Niaje', 'Uko sure?', 'Hii ni noma'). Keep it readable."},
    "en": {"name": "English", "voice": "eng", "style": "Clear, punchy conversational English for a young African audience. Short sentences."},
    "fr": {"name": "Français", "voice": "fra", "style": "Français parlé, simple et dynamique, pour un jeune public africain francophone."},
    "pt": {"name": "Português", "voice": "por", "style": "Português coloquial e direto (Moçambique/Angola/Brasil), frases curtas."},
    "es": {"name": "Español", "voice": "spa", "style": "Español conversacional, directo y cercano, frases cortas."},
    "rw": {"name": "Kinyarwanda", "voice": "kin", "style": "Natural spoken Kinyarwanda; keep common English tech words."},
    "lg": {"name": "Luganda", "voice": "lug", "style": "Natural spoken Luganda as used in Kampala; keep common English tech words."},
    "so": {"name": "Soomaali", "voice": "som", "style": "Natural spoken Somali; keep common English tech words."},
    "yo": {"name": "Yorùbá", "voice": "yor", "style": "Natural spoken Yoruba; keep common English tech words."},
    "ha": {"name": "Hausa", "voice": "hau", "style": "Natural spoken Hausa; keep common English tech words."},
    "zu": {"name": "isiZulu", "voice": "zul", "style": "Natural spoken isiZulu; keep common English tech words."},
}


def get(code):
    return LANGS.get(code or "sw", LANGS["sw"])
