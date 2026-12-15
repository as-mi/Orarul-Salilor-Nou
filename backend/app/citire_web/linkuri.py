"""Ce linkuri acceptă citirea web (portat din aplicația veche, `worker/incarcare.py`).

Serverul chiar deschide adresa într-un browser, deci nu lăsăm un admin (sau un cont de admin
compromis) să-l trimită oriunde în rețea: doar Drive și scurtătorul folosit pe pagina FMI.
"""
from __future__ import annotations

from urllib.parse import urlsplit

GAZDE_PERMISE = ("drive.google.com", "docs.google.com", "bit.ly")


class LinkRespins(ValueError):
    """Linkul duce în altă parte decât pe Drive."""


def valideaza_link(url: str) -> str | None:
    """Mesajul de eroare pentru un link care nu poate fi un orar, sau None dacă e în regulă."""
    url = (url or "").strip()
    if not url:
        return "lipsește linkul"
    try:
        parti = urlsplit(url)
    except ValueError:
        return "linkul nu e o adresă validă"
    if parti.scheme != "https":
        return "linkul trebuie să înceapă cu https://"
    gazda = (parti.hostname or "").lower()
    if gazda not in GAZDE_PERMISE:
        return f"linkul trebuie să fie de pe {', '.join(GAZDE_PERMISE)}"
    if parti.username or parti.password or parti.port:
        return "linkul nu poate conține utilizator, parolă sau port"
    return None


def rezolva_link(url: str, *, salturi: int = 4) -> str:
    """Adresa de pe Drive la care duce linkul, urmând redirectările unui scurtător.

    Un `bit.ly` poate trimite oriunde, inclusiv către o adresă din rețeaua serverului. Urmăm noi
    redirectările, fără să descărcăm nimic, și acceptăm rezultatul doar dacă fiecare pas rămâne
    pe gazdele permise și ultimul e pe Drive.
    """
    import httpx

    for _ in range(salturi):
        if eroare := valideaza_link(url):
            raise LinkRespins(eroare)
        if urlsplit(url).hostname != "bit.ly":
            return url
        raspuns = httpx.get(url, follow_redirects=False, timeout=20)
        tinta = raspuns.headers.get("location")
        if not raspuns.is_redirect or not tinta:
            raise LinkRespins("linkul scurt nu duce nicăieri")
        url = tinta
    raise LinkRespins("linkul are prea multe redirectări")
