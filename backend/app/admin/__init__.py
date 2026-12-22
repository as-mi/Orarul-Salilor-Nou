"""Panoul de admin: fiecare acțiune are routerul ei, toate sub /api/admin. Panoul e deschis oricărui
cont cu măcar o permisiune; fiecare secțiune își cere permisiunea ei (app/permisiuni.py)."""
from fastapi import APIRouter, Depends

from .calendar import router as calendar
from .campanie import router as campanie
from .citire_web import router as citire_web
from .deps import cere_admin, cere_panou, cere_permisiune
from .generator import router as generator
from .incarcare import router as incarcare
from .interfata import router as interfata
from .overview import router as overview
from .sali import router as sali
from .schema import router as schema
from .sesizari import router as sesizari
from .structura import router as structura
from .utilizatori import router as utilizatori
from ..tutoriate.admin import router as tutoriate

router = APIRouter(prefix="/api/admin", dependencies=[Depends(cere_panou)])

# campanie înaintea generatorului: rutele lui fixe („/disponibilitate/stare”) nu trebuie
# prinse de cele cu parametri („/disponibilitate/{prid}”)
for r, garda in (
    (overview, None),
    # schema arată toate rândurile, inclusiv conturile: doar adminii
    (schema, cere_admin),
    (incarcare, cere_permisiune("incarcare")),
    # coada de verificare e și pentru „review”; pornirea și aplicarea cer „incarcare” (pe rută)
    (citire_web, cere_permisiune("incarcare", "review")),
    (structura, cere_permisiune("structura")),
    # generatorul publică orarul oficial: n-are o permisiune a lui, rămâne la admini
    (campanie, cere_admin),
    (generator, cere_admin),
    # rezervările țin de evenimente; blocarea unei săli cere admin (pe rută)
    (sali, cere_permisiune("evenimente")),
    (calendar, cere_permisiune("evenimente")),
    (utilizatori, cere_permisiune("utilizatori")),
    (sesizari, cere_permisiune("sesizari")),
    (interfata, cere_permisiune("interfata")),
    (tutoriate, cere_permisiune("tutoriate")),
):
    router.include_router(r, dependencies=[Depends(garda)] if garda else [])
