"""Rutele responsabililor de tutoriate: `/api/admin/tutoriate/*`."""
from __future__ import annotations

from fastapi import APIRouter

from . import aplicatii, campanie, criterii, export, formular, pozitii, publicare, rulari, stergere

router = APIRouter(prefix="/tutoriate", tags=["admin tutoriate"])
router.include_router(campanie.router)
router.include_router(pozitii.router)
router.include_router(formular.router)
router.include_router(aplicatii.router)
router.include_router(criterii.router)
router.include_router(rulari.router)
router.include_router(publicare.router)
router.include_router(export.router)
router.include_router(stergere.router)
