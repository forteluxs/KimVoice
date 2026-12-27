"""Pronunciation hints for mixed Indonesian narration and native-language segments."""
from typing import Literal

SpeechLanguage = Literal["id","en","ar","auto"]

ARABIC_SYMBOLS = {"ﷺ":" صلى الله عليه وسلم", "ﷻ":" جل جلاله"}
ENGLISH_SYMBOLS = {"ﷺ":" peace and blessings be upon him", "ﷻ":" glorified and exalted is He"}

# Acronyms are case-sensitive to avoid turning ordinary words into letter names.
INITIALS_ID = {
    "AI":"éi ai", "API":"ei pi ai", "CPU":"si pi yu", "GPU":"ji pi yu",
    "UI":"yu ai", "UX":"yu eks", "TTS":"ti ti es", "LLM":"el el em",
    "USB":"yu es bi", "CEO":"si i ou", "CTO":"si ti ou", "PDF":"pi di ef",
}
INITIALS_EN = {key:" ".join(key) for key in INITIALS_ID}
MIXED = {
    "السلام عليكم ورحمة الله وبركاته":"Assalamualaikum warahmatullahi wabarakatuh",
    "وعليكم السلام":"Waalaikumsalam", "بسم الله الرحمن الرحيم":"Bismillahirrahmanirrahim",
    "الحمد لله رب العالمين":"Alhamdulillahi rabbil alamin",
    "ما شاء الله":"Masya Allah", "الله أكبر":"Allahu akbar",
    "صلى الله عليه وسلم":"sallallahu alaihi wasallam",
    "رضي الله عنهم":"radhiyallahu anhum", "رضي الله عنها":"radhiyallahu anha",
    "رسول الله":"Rasulullah", "أستغفر الله":"Astaghfirullah",
    "software":"softwer", "podcast":"podkes", "YouTube":"Yutub",
    "voice over":"vois over", "voice-over":"vois over", "online":"onlain",
    "microphone":"maikrofon", "download":"daunlod", "upload":"aplod",
}
