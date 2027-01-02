"""What anybody can see without signing in: the cover of the gym and its photos (prototype 2026)."""
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from sqlalchemy import select

from .. import audit
from ..db import today
from ..deps import DB, get_or_404, require
from ..models import Activity, Branch, ClassSession, ClassStatus, Picture, Product, User
from ..schemas import ActivityOut, BranchOut, GymActivity, GymOut, PictureOut

router = APIRouter(tags=['portada y fotos'])
ActivityWriter = Annotated[User, Depends(require('classes.write'))]
ProductWriter = Annotated[User, Depends(require('stock.write'))]
Photo = Annotated[UploadFile, File()]
MAX_PICTURE = 3_000_000
# How each format starts. An SVG can carry a script, so it is not one of them.
SIGNATURES = {'image/png': b'\x89PNG\r\n\x1a\n', 'image/jpeg': b'\xff\xd8\xff', 'image/webp': b'RIFF'}


@router.get('/gym', response_model=GymOut)
def gym(db: DB):
    """The branches, and what is given in the next seven days."""
    days: dict[int, set[int]] = {}
    classes = db.execute(select(ClassSession.activity_id, ClassSession.day).where(
        ClassSession.day >= today(), ClassSession.day < today() + timedelta(days=7),
        ClassSession.status != ClassStatus.CANCELLED)).all()
    for activity_id, day in classes:
        days.setdefault(activity_id, set()).add(day.weekday())
    return GymOut(
        branches=[BranchOut.model_validate(b) for b in db.scalars(select(Branch).order_by(Branch.id))],
        activities=[GymActivity(**ActivityOut.model_validate(a).model_dump(), days=sorted(days.get(a.id, ())))
                    for a in db.scalars(select(Activity).order_by(Activity.id))],
        weekly_classes=len(classes))


@router.get('/pictures/{picture_id}')
def picture(picture_id: int, db: DB):
    """A new photo has another number, so the browser can keep this one for good."""
    found = get_or_404(db, Picture, picture_id, 'la foto')
    return Response(found.content, media_type=found.content_type, headers={
        'Cache-Control': 'public, max-age=31536000, immutable', 'X-Content-Type-Options': 'nosniff'})


def _replace(db: DB, user: User, owner: Activity | Product, new: Picture | None) -> PictureOut:
    old = db.get(Picture, owner.picture_id) if owner.picture_id else None
    if new:
        db.add(new)
        db.flush()
    owner.picture_id = new.id if new else None
    db.flush()
    if old:
        db.delete(old)
    audit.record(db, user, 'update', 'activity' if isinstance(owner, Activity) else 'product', owner.id,
                 {'picture': 'changed' if new else 'removed'})
    db.commit()
    return PictureOut(picture_id=owner.picture_id)


async def _read(file: UploadFile) -> Picture:
    content = await file.read(MAX_PICTURE + 1)
    if len(content) > MAX_PICTURE:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, 'La foto supera los 3 MB')
    signature = SIGNATURES.get(file.content_type or '')
    if signature is None or not content.startswith(signature):
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, 'La foto tiene que ser JPG, PNG o WebP')
    return Picture(content_type=file.content_type, content=content)


@router.put('/activities/{activity_id}/picture', response_model=PictureOut)
async def set_activity_picture(activity_id: int, db: DB, user: ActivityWriter, file: Photo):
    return _replace(db, user, get_or_404(db, Activity, activity_id, 'la actividad'), await _read(file))


@router.delete('/activities/{activity_id}/picture', response_model=PictureOut)
def remove_activity_picture(activity_id: int, db: DB, user: ActivityWriter):
    return _replace(db, user, get_or_404(db, Activity, activity_id, 'la actividad'), None)


@router.put('/products/{product_id}/picture', response_model=PictureOut)
async def set_product_picture(product_id: int, db: DB, user: ProductWriter, file: Photo):
    return _replace(db, user, get_or_404(db, Product, product_id, 'el producto'), await _read(file))


@router.delete('/products/{product_id}/picture', response_model=PictureOut)
def remove_product_picture(product_id: int, db: DB, user: ProductWriter):
    return _replace(db, user, get_or_404(db, Product, product_id, 'el producto'), None)
