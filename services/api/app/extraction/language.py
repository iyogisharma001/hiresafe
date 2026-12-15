"""Rough language detection: English, Hindi (Devanagari) or Hinglish (Hindi in Latin script)."""

import re
from typing import Literal

Language = Literal["en", "hi", "hinglish"]

_DEVANAGARI = re.compile(r"[ऀ-ॿ]")
_LETTERS = re.compile(r"[A-Za-zऀ-ॿ]")
_HINGLISH_WORDS = re.compile(
    r"(?i)\b(?:hai|hain|ho|gaya|gayi|karo|karein|kare|aap|aapka|aapko|aapke|hum|humko|ke|ki|ka|"
    r"liye|nahi|nahin|mat|bhejo|bhejna|kal|aaj|sirf|bas|kya|warna|wala|wali|ghar|kaam|naukri|"
    r"rupay|jama|zarurat|lekin|aur|bhi|se|pe|me|mein)\b"
)


def detect_language(text: str) -> Language:
    letters = len(_LETTERS.findall(text)) or 1
    if len(_DEVANAGARI.findall(text)) / letters > 0.3:
        return "hi"
    words = max(len(text.split()), 1)
    if len(_HINGLISH_WORDS.findall(text)) / words > 0.12:
        return "hinglish"
    return "en"
