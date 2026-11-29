"""Delete unused catalog entries without cascading into business history."""
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from ..extensions import db


class CatalogEntryInUse(ValueError):
    pass


def delete_unused_entry(entry, *, owned_tables=()):
    table = entry.__table__
    primary_key = next(iter(table.primary_key.columns))
    value = getattr(entry, primary_key.name)
    # Check every registered foreign key, including CRM and skin mappings. Only
    # package composition rows are owned by their parent and may be removed.
    for related in db.metadata.tables.values():
        if related.name in owned_tables:
            continue
        for foreign_key in related.foreign_keys:
            if foreign_key.column is primary_key:
                exists = db.session.execute(select(foreign_key.parent).where(
                    foreign_key.parent == value).limit(1)).first()
                if exists is not None:
                    raise CatalogEntryInUse()
    try:
        db.session.delete(entry)
        db.session.commit()
    except IntegrityError as error:
        db.session.rollback()
        # A concurrent booking or purchase may have added a reference since
        # the checks above. Database constraints remain the final guard.
        raise CatalogEntryInUse() from error
